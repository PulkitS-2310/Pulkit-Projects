#include "kernel/types.h"
#include "user/user.h"

#define WORK_ITERATIONS 30000000
#define FAIR_WORK_ITERATIONS 150000000

static void
check(int condition, const char *message)
{
  if (!condition) {
    printf("nicetest: %s\n", message);
    exit(1);
  }
}

static uint
cpu_work(uint64 iterations)
{
  volatile uint64 checksum = 0;
  for (uint64 i = 0; i < iterations; i++)
    checksum += i ^ (checksum >> 3);
  return (uint)checksum;
}

static int
logging_test(void)
{
  int pid, status;

  printf("logprobe: nice-disabled begin\n");
  printf("logprobe: nice-disabled pid %d\n", getpid());
  if (nice(getpid(), 0) != 0)
    return 1;
  printf("logprobe: nice-disabled end\n");

  printf("logprobe: disabled begin\n");
  pid = fork();
  if (pid < 0)
    return 1;
  if (pid == 0) {
    cpu_work(WORK_ITERATIONS);
    exit(0);
  }
  if (wait(&status) != pid || status != 0)
    return 1;
  printf("logprobe: disabled end\n");

  if (startLogging() != 0)
    return 1;
  printf("logprobe: enabled begin\n");
  printf("logprobe: nice-enabled pid %d\n", getpid());
  if (nice(getpid(), 0) != 0) {
    stopLogging();
    return 1;
  }
  pid = fork();
  if (pid < 0) {
    stopLogging();
    return 1;
  }
  if (pid == 0) {
    if (nice(getpid(), 1) != 1)
      exit(1);
    cpu_work(WORK_ITERATIONS);
    exit(0);
  }
  if (wait(&status) != pid || status != 0) {
    stopLogging();
    return 1;
  }
  stopLogging();

  printf("logprobe: disabled after begin\n");
  pid = fork();
  if (pid < 0)
    return 1;
  if (pid == 0) {
    cpu_work(WORK_ITERATIONS);
    exit(0);
  }
  if (wait(&status) != pid || status != 0)
    return 1;
  printf("logprobe: disabled after end\n");
  printf("nicetest: logging probe complete\n");
  return 0;
}

static void
fair_work(int gatefd, int donefd, char tag)
{
  char start;
  if (read(gatefd, &start, 1) != 1)
    exit(1);
  close(gatefd);

  uint checksum = cpu_work(FAIR_WORK_ITERATIONS);
  if (write(donefd, &tag, 1) != 1)
    exit(1);
  printf("fair: child %c pid %d done (%x)\n", tag, getpid(), checksum);
  exit(0);
}

static int
fairness_test(void)
{
  int gate[2], done[2], first, second, status;
  char starts[2] = {'a', 'b'};
  char order[2];

  if (pipe(gate) < 0 || pipe(done) < 0)
    return 1;
  if (startLogging() != 0)
    return 1;
  if (nice(getpid(), -20) != -20) {
    stopLogging();
    return 1;
  }

  first = fork();
  if (first < 0)
    return 1;
  if (first == 0) {
    close(gate[1]);
    close(done[0]);
    fair_work(gate[0], done[1], 'A');
  }
  if (nice(first, 0) != 0)
    return 1;

  second = fork();
  if (second < 0)
    return 1;
  if (second == 0) {
    close(gate[1]);
    close(done[0]);
    fair_work(gate[0], done[1], 'B');
  }
  if (nice(second, 0) != 0)
    return 1;

  printf("fair: pids %d %d\n", first, second);
  close(gate[0]);
  close(done[1]);
  if (write(gate[1], starts, sizeof(starts)) != sizeof(starts))
    return 1;
  close(gate[1]);

  if (read(done[0], &order[0], 1) != 1 || read(done[0], &order[1], 1) != 1)
    return 1;
  close(done[0]);
  if (wait(&status) < 0 || status != 0 ||
      wait(&status) < 0 || status != 0) {
    stopLogging();
    return 1;
  }
  stopLogging();
  printf("fair: completion order %c %c\n", order[0], order[1]);
  printf("nicetest: fairness probe complete\n");
  return 0;
}

int
main(int argc, char *argv[])
{
  if (argc == 2 && strcmp(argv[1], "logging") == 0)
    exit(logging_test());
  if (argc == 2 && strcmp(argv[1], "fair") == 0)
    exit(fairness_test());

  int pid, status;

  pid = getpid();
  check(nice(pid, 0) == 0, "default nice value");
  check(nice(pid, 5) == 5, "positive increment");
  check(nice(pid, -3) == 2, "negative increment");
  check(nice(pid, 20) == 19, "upper clamp at +19");
  check(nice(pid, 1) == 19, "upper clamp remains +19");
  check(nice(pid, -38) == -19, "lower bound before clamp");
  check(nice(pid, -1) == -20, "lower clamp at -20");
  check(nice(pid, -1) == -20, "lower clamp remains -20");
  startLogging();
  check(nice(pid, 15) == -5, "logged nice update");
  stopLogging();

  check(nice(getpid(), 5) == 0, "restore valid PID to nice zero");
  check(nice(getpid(), 0) == 0, "invalid PID control starts at nice zero");
  check(nice(getpid(), 1) == 1, "valid nice-zero PID increments to one");
  check(nice(getpid(), -1) == 0, "restore valid PID to nice zero");
  pid = fork();
  check(pid >= 0, "fork for nonexistent PID test");
  if (pid == 0)
    exit(0);
  check(wait(&status) == pid, "wait for child before nonexistent PID test");
  check(nice(pid, 1) == 0, "nonexistent PID returns zero");

  check(nice(getpid(), 100) == 19, "set parent nice value before fork");
  pid = fork();
  check(pid >= 0, "fork for child default test");
  if (pid == 0) {
    check(nice(getpid(), 0) == 0, "child starts at nice zero");
    exit(0);
  }
  check(wait(&status) == pid, "wait for child default test");
  check(status == 0, "child nice value test failed");

  printf("nicetest: OK\n");
  exit(0);
}
