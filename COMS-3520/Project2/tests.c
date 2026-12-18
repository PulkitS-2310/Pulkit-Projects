/*
 * tests.c -- your tests for journal.c
 * COM S 3520 Project 2 (Fall 2026)
 *
 * Build and run:
 *   make tests            build ./tests
 *   ./tests               run every test once
 *   ./tests NAME          run one test
 *   ./tests all 7 100     run every test 100 times, seeds 7 to 106
 *   make simple           run every test on the simple version
 *
 * Adding a test:
 *   1. Write a function static void t_NAME(void), like t_example_immediate
 *      below.
 *   2. Above it, write a comment that names the rule it checks.
 *   3. Add it, with its name and a one-line description, to the tests table
 *      above main.
 * Section 2.6 of the handout lists the tests your tests.c must contain;
 * testlib.h and blockservice.h list the helpers.
 *
 * Rules for every test (Section 2.6):
 *   - Call bs_mode (if needed) and then init_journal once, at the start.
 *   - Use each write_id once, from 1 to 100000.
 *   - Use only the functions in journal.h, blockservice.h and testlib.h:
 *     the autograder builds your tests with its own blockservice.c and
 *     testlib.c.
 *   - When writes are held, make the requests with start_client, not
 *     request: a test thread stuck in request_write never reaches
 *     bs_release.
 *   - End every test by releasing any holds, waiting for every request with
 *     wait_for_writes, and calling check_protocol(BS_CHECK_ALL_DONE), adding
 *     BS_CHECK_FIFO when one client makes all the requests. A test that
 *     returns with writes still pending checks less than it seems, and can
 *     pass on one machine and fail on another.
 */
#include <pthread.h>
#include <semaphore.h>
#include <stdio.h>
#include "testlib.h"

/* Project path. GenAI path: leave this as 0.
 * No-GenAI path: change it to 1 (no-GenAI handout, Section 3.1).
 * The autograder reads this line to choose your rubric, and ./tests prints
 * the path it says on its first line. */
#define NO_GENAI_PATH 0

/* Shorthand for BUFFER_SIZE (journal.h), handy when a test checks a count
 * that depends on the buffer size, as fill_count does. */
#define B BUFFER_SIZE

/* Example. Rule: when every write completes immediately, every request
 * finishes (write_complete is called once for each write) and commits
 * exactly once (one TxE per request). */
static void t_example_immediate(void) {
    bs_mode(BS_IMMEDIATE);      /* before init_journal */
    init_journal();
    for (int id = 1; id <= 10; id++)
        request(id);    /* notes the request, then calls request_write */
    wait_for_writes(10);
    int txe = bs_issued(BS_TXE, BS_ANY);
    TEST_ASSERT(txe == 10,
                "%d txe writes issued for 10 requests, expected 10", txe);
    check_protocol(BS_CHECK_ALL_DONE | BS_CHECK_FIFO);
}

/* Rule: random asynchronous completions preserve all phase barriers,
 * single occupancy of each stage, and FIFO completion for one client. */
static void t_protocol_random(void) {
    bs_mode(BS_ASYNC);
    init_journal();
    start_client(1, 10);
    wait_for_writes(10);
    check_protocol(BS_CHECK_ALL_DONE | BS_CHECK_FIFO);
}

/* Rule: immediate completions inside issue calls preserve all phase
 * barriers, single occupancy of each stage, and FIFO order for one client. */
static void t_protocol_immediate(void) {
    bs_mode(BS_IMMEDIATE);
    init_journal();
    start_client(1, 10);
    wait_for_writes(10);
    check_protocol(BS_CHECK_ALL_DONE | BS_CHECK_FIFO);
}

/* Rule: holding the first TxE prevents every request from finishing;
 * releasing it allows all ten requests to finish in protocol/FIFO order. */
static void t_txe_delay(void) {
    bs_mode(BS_ASYNC);
    init_journal();
    bs_hold(BS_TXE, 1);
    start_client(1, 10);

    /* Do not wait forever for TxE: the simple journal can abandon the
     * first request before issuing it. Also give the client time to start
     * before using quiet, which does not itself wait for client startup. */
    for (int ms = 0; ms < 500; ms += 5) {
        if (bs_issued(BS_TXE, 1) || clients_returned() == 10) break;
        sleep_ms(5);
    }
    bs_wait_quiet();
    int txe_issued = bs_issued(BS_TXE, 1);
    int txe_done = bs_completed(BS_TXE, 1);
    int bitmap = bs_issued(BS_BITMAP, 1);
    int inode = bs_issued(BS_INODE, 1);
    int finished = bs_write_completes();

    /* Release before any assertion, including when TxE was never issued.
     * Missing TxE/progress is diagnosed by wait_for_writes below. */
    bs_release(BS_TXE, 1);
    TEST_ASSERT(txe_done == 0, "held TxE(1) completed %d times", txe_done);
    TEST_ASSERT(bitmap == 0 && inode == 0,
                "request 1 checkpointed while TxE was held");
    TEST_ASSERT(finished == 0,
                "%d requests completed while TxE(1) was held", finished);
    wait_for_writes(10);
    TEST_ASSERT(txe_issued == 1,
                "TxE(1) was not issued during the held observation period");
    check_protocol(BS_CHECK_ALL_DONE | BS_CHECK_FIFO);
}

/* Rule: each of the four initial writes must complete before its request
 * issues TxE; after each hold is released, the request must finish. */
static void t_hold_each_kind(void) {
    const int kinds[] = { BS_DATA, BS_TXB, BS_JBITMAP, BS_JINODE };
    bs_mode(BS_ASYNC);
    init_journal();

    for (int i = 0; i < 4; i++) {
        int kind = kinds[i], id = i + 1;
        bs_hold(kind, id);
        start_client(id, 1);

        /* Quiet alone does not establish that the client has started.
         * Bound this wait so a broken journal cannot strand the hold. */
        for (int ms = 0; ms < 500 && !bs_issued(kind, id); ms += 5)
            sleep_ms(5);
        bs_wait_quiet();
        int issued = bs_issued(kind, id);
        int completed = bs_completed(kind, id);
        int txe = bs_issued(BS_TXE, id);

        /* Check the held-state snapshot only after releasing the hold,
         * so even an assertion failure leaves no hold installed. */
        bs_release(kind, id);
        TEST_ASSERT(issued == 1,
                    "write %d: held %s was not issued exactly once", id,
                    bs_kind_name(kind));
        TEST_ASSERT(completed == 0,
                    "write %d: %s completed while held", id,
                    bs_kind_name(kind));
        TEST_ASSERT(txe == 0,
                    "write %d: TxE issued while %s was held", id,
                    bs_kind_name(kind));

        /* Counts are cumulative. The simple journal may abandon this
         * request without issuing TxE; requiring completion catches that. */
        wait_for_writes(id);
        check_protocol(BS_CHECK_ALL_DONE | BS_CHECK_FIFO);
    }
}

/* Bounded observation helpers: a timeout is recorded as missing progress,
 * not asserted here, so callers can always release their holds first. */
static int initial_done(int id) {
    return bs_completed(BS_DATA, id) == 1
        && bs_completed(BS_TXB, id) == 1
        && bs_completed(BS_JBITMAP, id) == 1
        && bs_completed(BS_JINODE, id) == 1;
}

static void observe_issue(int kind, int id) {
    for (int ms = 0; ms < 500 && !bs_issued(kind, id); ms += 5)
        sleep_ms(5);
}

static int observe_initial(int id) {
    for (int ms = 0; ms < 500; ms += 5) {
        if (initial_done(id)) return 1;
        sleep_ms(5);
    }
    return initial_done(id);
}

/* Rule: while request 1 waits for TxE, the initial-write worker must be
 * able to finish request 2, but request 2 must not enter the TxE stage. */
static void t_pipeline(void) {
    bs_mode(BS_ASYNC);
    init_journal();
    bs_hold(BS_TXE, 1);
    start_client(1, 2);
    observe_issue(BS_TXE, 1);
    int next_initial = observe_initial(2);
    int held_issued = bs_issued(BS_TXE, 1);
    int held_done = bs_completed(BS_TXE, 1);
    int next_txe = bs_issued(BS_TXE, 2);
    bs_release(BS_TXE, 1);

    TEST_ASSERT(held_issued == 1 && held_done == 0,
                "pipeline: TxE(1) did not remain issued and held");
    TEST_ASSERT(next_initial,
                "pipeline: request 2 did not finish its initial writes while TxE(1) was held");
    TEST_ASSERT(next_txe == 0,
                "pipeline: TxE(2) issued while request 1 occupied the TxE stage");
    wait_for_writes(2);
    check_protocol(BS_CHECK_ALL_DONE | BS_CHECK_FIFO);
}

/* Rule: each stage has at most one occupant, while other stages can
 * progress. Separate holds exercise initial writes, TxE, and checkpointing. */
static void t_one_per_stage(void) {
    const int held_kinds[] = { BS_DATA, BS_TXE, BS_BITMAP };
    const int first_ids[] = { 1, 3, 5 };
    bs_mode(BS_ASYNC);
    init_journal();

    for (int stage = 0; stage < 3; stage++) {
        int first = first_ids[stage], next = first + 1;
        int n = stage == 2 ? 3 : 2;
        int kind = held_kinds[stage];
        bs_hold(kind, first);
        start_client(first, n);
        observe_issue(kind, first);

        int overlap = 1;
        if (stage == 1) overlap = observe_initial(next);
        if (stage == 2) {
            /* With the checkpoint worker blocked, request 6 may commit
             * and request 7 may finish initial writes. */
            for (int ms = 0; ms < 500; ms += 5) {
                if (bs_completed(BS_TXE, next) == 1
                    && initial_done(next + 1)) break;
                sleep_ms(5);
            }
            overlap = bs_completed(BS_TXE, next) == 1
                && initial_done(next + 1);
        }
        bs_wait_quiet();
        int issued = bs_issued(kind, first);
        int done = bs_completed(kind, first);
        int premature = 0;
        int lo = stage == 0 ? BS_DATA : (stage == 1 ? BS_TXE : BS_BITMAP);
        int hi = stage == 0 ? BS_JINODE : (stage == 1 ? BS_TXE : BS_INODE);
        for (int k = lo; k <= hi; k++) premature += bs_issued(k, next);
        bs_release(kind, first);

        TEST_ASSERT(issued == 1 && done == 0,
                    "one_per_stage: %s(%d) did not remain issued and held",
                    bs_kind_name(kind), first);
        TEST_ASSERT(premature == 0,
                    "one_per_stage: request %d entered occupied stage %d",
                    next, stage + 1);
        TEST_ASSERT(overlap,
                    "one_per_stage: other stages did not progress while stage %d was held",
                    stage + 1);
        wait_for_writes(first + n - 1);
        check_protocol(BS_CHECK_ALL_DONE | BS_CHECK_FIFO);
    }
}

/* Rule/experiment: a held first TxE exposes bounded-buffer backpressure.
 * Record actual counts before release; do not substitute predicted counts.
 * After release, all submitted requests must finish in protocol/FIFO order. */
static void t_fill_count(void) {
    int n = 3 * B + 5;
    bs_mode(BS_ASYNC);
    init_journal();
    bs_hold(BS_TXE, 1);
    start_client(1, n);
    observe_issue(BS_TXE, 1);

    /* Require an observation window as well as stable counts. Neither
     * quiet nor stable counts alone prove that every worker has run. */
    int last_data = -1, last_returned = -1, stable = 0;
    for (int ms = 0; ms < 1000; ms += 5) {
        sleep_ms(5);
        int data = bs_issued(BS_DATA, BS_ANY);
        int returned = clients_returned();
        stable = data == last_data && returned == last_returned ? stable + 1 : 0;
        last_data = data;
        last_returned = returned;
        if (ms >= 100 && stable >= 20) break;
    }
    bs_wait_quiet();
    int data = bs_issued(BS_DATA, BS_ANY);
    int returned = clients_returned();
    int stuck = output_contains("thread stuck because of full buffer");
    int issued = bs_issued(BS_TXE, 1);
    int done = bs_completed(BS_TXE, 1);
    int finished = bs_write_completes();

    /* stderr keeps the observations separate from the journal's captured
     * stdout. Report while the hold is still installed, even on serial code.
     * The shared message text alone cannot identify which worker printed it. */
    fprintf(stderr,
            "fill_count observed while TxE(1) held: BUFFER_SIZE=%d, "
            "data writes=%d, returned calls=%d, full-buffer message=%s\n",
            B, data, returned, stuck ? "present" : "absent");
    bs_release(BS_TXE, 1);

   /* Release the hold and allow all requests to finish first. */
bs_release(BS_TXE, 1);
wait_for_writes(n);
check_protocol(BS_CHECK_ALL_DONE | BS_CHECK_FIFO);


TEST_ASSERT(issued == 1 && done == 0,
            "fill_count: TxE(1) did not remain issued and held");

TEST_ASSERT(finished == 0,
            "fill_count: %d requests finished while TxE(1) was held",
            finished);

TEST_ASSERT(data == B + 2,
            "fill_count: expected %d data writes, got %d",
            B + 2, data);

TEST_ASSERT(returned == 2 * B + 2,
            "fill_count: expected %d returned calls, got %d",
            2 * B + 2, returned);

TEST_ASSERT(stuck,
            "fill_count: required full-buffer message was absent");
}

/* Rule: one ordered client must receive exactly one final completion per
 * request, in its request order, despite asynchronous disk completions. */
static void t_fifo(void) {
    bs_mode(BS_ASYNC);
    init_journal();
    start_client(1, 20);
    wait_for_writes(20);
    check_protocol(BS_CHECK_ALL_DONE | BS_CHECK_FIFO);
}

/* Rule: four concurrent clients must finish all 400 requests without
 * violating phase barriers or single occupancy of each pipeline stage.
 * Global FIFO checking is not meaningful across multiple clients. */
static void t_stress(void) {
    bs_mode(BS_ASYNC);
    bs_perturb(20, 100);
    init_journal();

    for (int client = 0; client < 4; client++)
        start_client(1 + client * 100, 100);

    /* No holds are installed. Wait for every client's requests before
     * checking the complete log and returning from the test. */
    wait_for_writes(400);
    check_protocol(BS_CHECK_ALL_DONE);
}

/* The tests: { name, function, one-line description }. */
static const test_t tests[] = {
    { "example_immediate", t_example_immediate,
      "immediate completion: 10 requests finish" },
    { "protocol_random", t_protocol_random,
      "asynchronous completion preserves protocol and FIFO order" },
    { "protocol_immediate", t_protocol_immediate,
      "immediate completion preserves protocol and FIFO order" },
    { "txe_delay", t_txe_delay,
      "held first TxE blocks completion; release restores progress" },
    { "hold_each_kind", t_hold_each_kind,
      "each initial write must complete before TxE is issued" },
    { "pipeline", t_pipeline,
      "initial writes progress while an earlier TxE is held" },
    { "one_per_stage", t_one_per_stage,
      "one occupant per stage with progress in other stages" },
    { "fill_count", t_fill_count,
      "verify exact buffer-fill counts and full-buffer message" },
    { "fifo", t_fifo,
      "asynchronous final completions follow one client's request order" },
    { "stress", t_stress,
      "400 requests from four concurrent clients preserve the protocol" },
};

int main(int argc, char **argv) {
    printf("Path: %s (NO_GENAI_PATH is %d in tests.c)\n",
           NO_GENAI_PATH ? "no-GenAI" : "GenAI", NO_GENAI_PATH);
    int ntests = (int)(sizeof tests / sizeof tests[0]);
    return run_tests(tests, ntests, argc, argv);
}
