// Project 1C: scheduling policies.
//
// This is the file you modify. The scheduler framework in proc.c
// calls the functions below; it already handles locking and the
// context switch, so a policy only decides which process runs next
// and when the running process should be preempted.
//
// Each policy has an ID. Select one at run time with the
// set_scheduler(id) system call (for example: wl 2 1). To try a
// different setting, such as another quantum, give it its own ID.
// SCHED_MLFQ (ID 3): multi-level feedback queue with Q2/Q1/Q0 levels.
// SCHED_RR5 (ID 6): round robin with a 5-tick quantum.
//
// Rules for policy code (Section 2.2 of the project document):
//  1. The system has one CPU. These functions run with interrupts off
//     and must not sleep or acquire p->lock (the framework holds the
//     locks it needs).
//  2. policy_pick_next_proc() must only return a RUNNABLE process, or
//     0 if there is none.
//  3. A scheduler meant to be fair must not starve a job: every ready
//     job eventually runs. (Strict priority, ID 2, is the one
//     deliberate exception.)
//  4. A scheduler must not recognize a workload: do not read
//     p->wl_slot, workload IDs, process names, or pids to decide how
//     to treat a process.
//  5. policy_init(id) may be called more than once for the same ID,
//     including at the start of every workload run. Each call must
//     reset all of the scheduler's global state.
//  6. Do not modify the protected files (kernel/workload.c,
//     kernel/workload.h, user/wl.c).

// ID 3: MLFQ with three priority queues.
// ID 4: Nice-weighted Stride Scheduling.
// ID 5: Adaptive Quantum Stride Scheduling.
// ID 6: Round Robin with a 5-tick quantum.
// ID 10: MLFQ with a 30-tick priority boost.
// ID 11: MLFQ with 5-tick Q1 quantum and allotment.
// ID 12: MLFQ with an 8-tick Q0 quantum.

#include "types.h"
#include "param.h"
#include "memlayout.h"
#include "riscv.h"
#include "spinlock.h"
#include "proc.h"
#include "defs.h"

#define SCHED_RR     0 // round robin, 10-tick (100 ms) quantum: stock xv6
#define SCHED_RR1    1 // round robin, 1-tick (10 ms) quantum
#define SCHED_PRIO   2 // strict priority by nice (Project 1B), 10-tick quantum
#define SCHED_STRIDE 4 // stride scheduling by nice-weight fairness
#define SCHED_ADAPTIVE_STRIDE 5 // stride scheduling with adaptive quantum
#define SCHED_MLFQ   3 // multi-level feedback queue
#define SCHED_RR5    6 // round robin, 5-tick (50 ms) quantum
#define STRIDE_SCALE (1ULL << 24)

// Linux CFS weights for nice -20 .. 19, indexed by nice + 20
// (nice 0 has weight 1024). This is the same table user/wl.c uses
// for the fairness metric. For example, a fair-share scheduler can
// advance a process's vrt by (1 << 24) / nice_weight[p->nice + 20]
// for each tick it runs.
const int nice_weight[40] = {
  88761, 71755, 56483, 46273, 36291, 29154, 23254, 18705, 14949, 11916,
  9548,  7620,  6100,  4904,  3906,  3121,  2501,  1991,  1586,  1277,
  1024,  820,   655,   526,   423,   335,   272,   215,   172,   137,
  110,   87,    70,    56,    45,    36,    29,    23,    18,    15,
};

extern int logging;

static int quantum = 10; // ticks a process may run before preemption
static int last = -1;    // index in proc[] of the last process chosen
static int last_q[3] = {-1, -1, -1};
static int boost_tick = 0;
static int active_stride_quantum = 1;
static int mlfq_q1_quantum = 10;
static int mlfq_q0_quantum = 15;
static int mlfq_boost_interval = 60;
static int mlfq_q1_allotment = 10;

enum {
  SCHED_MLFQ_BOOST30 = 10,
  SCHED_MLFQ_Q1_5 = 11,
  SCHED_MLFQ_Q0_8 = 12,
};

static int
mlfq_policy(int id)
{
  return id == SCHED_MLFQ || id == SCHED_MLFQ_BOOST30 ||
         id == SCHED_MLFQ_Q1_5 || id == SCHED_MLFQ_Q0_8;
}

static uint64
stride_weight_for_nice(int nice)
{
  if (nice < -20)
    nice = -20;
  if (nice > 19)
    nice = 19;
  return nice_weight[nice + 20];
}

static int
stride_policy(int id)
{
  return id == SCHED_STRIDE || id == SCHED_ADAPTIVE_STRIDE;
}

static int
stride_adaptive_quantum(struct proc *running)
{
  int competitors = 0;

  for (struct proc *p = proc; p < &proc[NPROC]; p++)
    if (p->state == RUNNABLE || (p == running && p->state == RUNNING))
      competitors++;

  if (competitors <= 1)
    return 8;
  if (competitors <= 3)
    return 4;
  return 2;
}

static uint64
stride_step_for_nice(int nice)
{
  uint64 weight = stride_weight_for_nice(nice);
  if (weight == 0)
    return STRIDE_SCALE;
  return (STRIDE_SCALE + weight - 1) / weight;
}

static uint64
stride_min_pass(struct proc *skip)
{
  uint64 min_pass = ~0ULL;

  for (struct proc *p = proc; p < &proc[NPROC]; p++) {
    if (p == skip)
      continue;
    if (p->state != RUNNABLE && p->state != RUNNING)
      continue;
    if (p->vrt < min_pass)
      min_pass = p->vrt;
  }
  return min_pass;
}

static void
stride_normalize_pass(struct proc *p)
{
  uint64 min_other = stride_min_pass(p);

  if (min_other == ~0ULL)
    return;
  if (p->vrt < min_other)
    p->vrt = min_other;
}

static int
mlfq_level_from_nice(int nice)
{
  if (nice <= -10)
    return 2;
  if (nice <= 10)
    return 1;
  return 0;
}

static int
mlfq_quantum(int level)
{
  switch (level) {
  case 2:
    return 2;
  case 1:
    return mlfq_q1_quantum;
  default:
    return mlfq_q0_quantum;
  }
}

static int
mlfq_allotment(int level)
{
  switch (level) {
  case 2:
    return 2;
  case 1:
    return mlfq_q1_allotment;
  default:
    return 2147483647;
  }
}

static int
mlfq_start_level(struct proc *p)
{
  return mlfq_level_from_nice(p->nice);
}

static int
mlfq_need_boost(void)
{
  return ticks - boost_tick >= mlfq_boost_interval;
}

static void
mlfq_log_level_change(struct proc *p, int old_level, int new_level)
{
  if (!logging || old_level == new_level)
    return;
  printk("level %d %d %d->%d at %d\n", new_level, p->pid, old_level,
         new_level, ticks);
}

static void
mlfq_set_level(struct proc *p, int new_level)
{
  int old_level = p->level;

  if (old_level == new_level)
    return;
  p->level = new_level;
  mlfq_log_level_change(p, old_level, new_level);
}

static void
mlfq_boost(void)
{
  for (struct proc *p = proc; p < &proc[NPROC]; p++) {
    if (p->state == UNUSED)
      continue;

    int new_level = p->start_level;
    if (new_level < 1)
      new_level = 1;

    mlfq_set_level(p, new_level);
    p->used = 0;
  }
  boost_tick = ticks;
}

static int
mlfq_higher_ready(struct proc *p)
{
  for (int level = 2; level > p->level; level--) {
    for (int i = 1; i <= NPROC; i++) {
      struct proc *q = &proc[(last_q[level] + i) % NPROC];
      if (q->state == RUNNABLE && q->level == level)
        return 1;
    }
  }
  return 0;
}

// Called by set_scheduler(id), and again when a workload starts.
// Set up global state for policy id.
// Return 0 if id is a known policy, -1 otherwise.
int
policy_init(int id)
{
  switch (id) {
  case SCHED_RR:
  case SCHED_PRIO:
    quantum = 10;
    break;
  case SCHED_RR1:
    quantum = 1;
    break;
  case SCHED_STRIDE:
    quantum = 1;
    break;
  case SCHED_ADAPTIVE_STRIDE:
    quantum = 1;
    break;
  case SCHED_RR5:
    quantum = 5;
    break;
  case SCHED_MLFQ:
  case SCHED_MLFQ_BOOST30:
  case SCHED_MLFQ_Q1_5:
  case SCHED_MLFQ_Q0_8:
    quantum = 10;
    break;
  default:
    return -1;
  }
  active_stride_quantum = 1;
  mlfq_boost_interval = 60;
  mlfq_q1_quantum = 10;
  mlfq_q1_allotment = 10;
  mlfq_q0_quantum = 15;
  if (id == SCHED_MLFQ_BOOST30) {
    mlfq_boost_interval = 30;
  } else if (id == SCHED_MLFQ_Q1_5) {
    mlfq_q1_quantum = 5;
    mlfq_q1_allotment = 5;
  } else if (id == SCHED_MLFQ_Q0_8) {
    mlfq_q0_quantum = 8;
  }
  last = -1;
  for (int i = 0; i < 3; i++)
    last_q[i] = -1;
  boost_tick = ticks;
  return 0;
}

// Called when a process is created, and for every process when the
// policy changes or a workload starts. Initialize any per-process
// policy fields.
void
policy_proc_init(struct proc *p)
{
  p->qticks = 0;
  p->level = p->start_level = mlfq_level_from_nice(p->nice);
  p->used = 0;
  p->vrt = 0;
  if (stride_policy(sched_current))
    stride_normalize_pass(p);
}

// Round robin: the next RUNNABLE process after the last one chosen,
// scanning proc[] in a circle so no process is starved.
static struct proc *
pick_rr(void)
{
  for (int i = 1; i <= NPROC; i++) {
    struct proc *p = &proc[(last + i) % NPROC];
    if (p->state == RUNNABLE) {
      last = p - proc;
      return p;
    }
  }
  return 0;
}

// Strict priority: a RUNNABLE process with the lowest nice value;
// processes with equal nice take turns in round-robin order.
static struct proc *
pick_prio(void)
{
  int best = 100;

  for (struct proc *p = proc; p < &proc[NPROC]; p++)
    if (p->state == RUNNABLE && p->nice < best)
      best = p->nice;
  for (int i = 1; i <= NPROC; i++) {
    struct proc *p = &proc[(last + i) % NPROC];
    if (p->state == RUNNABLE && p->nice == best) {
      last = p - proc;
      return p;
    }
  }
  return 0;
}

// Choose the next process to run, or return 0 if none is RUNNABLE.
struct proc *
policy_pick_next_proc(void)
{
  if (mlfq_policy(sched_current)) {
    if (mlfq_need_boost())
      mlfq_boost();
    for (int level = 2; level >= 0; level--) {
      for (int i = 1; i <= NPROC; i++) {
        struct proc *p = &proc[(last_q[level] + i) % NPROC];
        if (p->state == RUNNABLE && p->level == level) {
          last_q[level] = p - proc;
          return p;
        }
      }
    }
    return 0;
  }

  if (stride_policy(sched_current)) {
    struct proc *best = 0;
    uint64 best_pass = ~0ULL;

    for (struct proc *p = proc; p < &proc[NPROC]; p++) {
      if (p->state != RUNNABLE)
        continue;
      if (p->vrt < best_pass) {
        best_pass = p->vrt;
        best = p;
      }
    }
    return best;
  }

  switch (sched_current) {
  case SCHED_PRIO:
    return pick_prio();
  default:
    return pick_rr();
  }
}

// Called just before the framework switches to p.
void
policy_dispatch(struct proc *p)
{
  p->qticks = 0; // a new quantum starts
  if (sched_current == SCHED_ADAPTIVE_STRIDE)
    active_stride_quantum = stride_adaptive_quantum(p);
}

// Called on every timer tick while p is running.
// Return 1 to preempt p, or 0 to let it keep running.
// A process is charged only for ticks that arrive while it is running.
// A loop of pause(1) wakes at a tick, runs briefly, and sleeps again
// before the next one, so it is never charged and cannot test a rule
// such as an allotment kept across sleeps. A test that is charged must
// keep the CPU across a tick, for example by spinning until uptime()
// changes before each pause(1); workload jobs are charged correctly.
int
policy_tick(struct proc *p)
{
  if (mlfq_policy(sched_current)) {
    if (mlfq_need_boost())
      mlfq_boost();

    p->used++;
    p->qticks++;

    int level = p->level;
    int allot = mlfq_allotment(level);
    if (p->used >= allot && level > 0) {
      int old = p->level;
      p->level = level - 1;
      p->used = 0;
      mlfq_log_level_change(p, old, p->level);
      return 1;
    }

    if (p->qticks >= mlfq_quantum(level)) {
      int old = p->level;
      if (level > 0) {
        p->level = level - 1;
        p->used = 0;
      }
      mlfq_log_level_change(p, old, p->level);
      return 1;
    }

    if (mlfq_higher_ready(p))
      return 1;
    return 0;
  }

  if (stride_policy(sched_current)) {
    p->qticks++;
    p->vrt += stride_step_for_nice(p->nice);
    if (sched_current == SCHED_ADAPTIVE_STRIDE)
      return p->qticks >= active_stride_quantum;
    return p->qticks >= quantum;
  }

  p->qticks++;
  return p->qticks >= quantum;
}

// Called when p wakes from sleep (for example, when its simulated I/O
// or a pause() ends) and becomes RUNNABLE again. Use it to decide how
// a waking process re-enters the policy; for example, a fair-share or
// stride policy may move a process that slept a long time up to the
// current minimum, so it cannot claim the CPU for the time it slept.
void
policy_wakeup(struct proc *p)
{
  if (stride_policy(sched_current))
    stride_normalize_pass(p);

  // MLFQ preserves the process's accumulated allotment across sleeps and
  // wakeups; only the boost or a nice-driven queue change should reset it.
}

// Called whenever p's nice value changes.
void
policy_nice(struct proc *p)
{
  if (stride_policy(sched_current))
    return;

  if (!mlfq_policy(sched_current))
    return;

  int new_start = mlfq_start_level(p);
  if (new_start == p->start_level)
    return;

  p->start_level = new_start;
  mlfq_set_level(p, new_start);
  p->used = 0;
}
