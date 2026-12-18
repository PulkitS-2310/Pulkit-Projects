#include "kernel/types.h"
#include "user/user.h"

static void
priority_work(int gatefd, int donefd, int nice_value)
{
  char start;
  volatile uint64 checksum = 0;

  if (read(gatefd, &start, 1) != 1) {
    printf("priority: failed to start child %d\n", getpid());
    exit(1);
  }
  close(gatefd);

  int actual_nice = nice(getpid(), 0);
  if (actual_nice != nice_value) {
    printf("priority: pid %d has nice %d, expected %d\n", getpid(),
           actual_nice, nice_value);
    exit(1);
  }
  for (uint64 i = 0; i < 5000000; i++)
    checksum += i ^ (checksum >> 3);

  char result = actual_nice == 5 ? '5' : 'A';
  if (write(donefd, &result, 1) != 1) {
    printf("priority: completion write failed for %d\n", getpid());
    exit(1);
  }
  printf("priority: pid %d nice %d finished work (%x)\n", getpid(), actual_nice,
         (uint)checksum);
  exit(0);
}

static int
priority_test(void)
{
  int done[2], gate[2];
  int pid10, pid5, status;
  char order[2], start[2] = {'x', 'x'};

  if (pipe(done) < 0 || pipe(gate) < 0) {
    printf("priority: pipe failed\n");
    return 1;
  }
  if (nice(getpid(), -20) != -20) {
    printf("priority: could not set parent nice value\n");
    return 1;
  }
  printf("priority: parent pid %d nice %d\n", getpid(), nice(getpid(), 0));

  pid10 = fork();
  if (pid10 < 0) {
    printf("priority: first fork failed\n");
    return 1;
  }
  if (pid10 == 0) {
    close(done[0]);
    close(gate[1]);
    priority_work(gate[0], done[1], 10);
  }
  if (nice(pid10, 10) != 10) {
    printf("priority: could not set first child nice value\n");
    return 1;
  }

  pid5 = fork();
  if (pid5 < 0) {
    printf("priority: second fork failed\n");
    return 1;
  }
  if (pid5 == 0) {
    close(done[0]);
    close(gate[1]);
    priority_work(gate[0], done[1], 5);
  }
  if (nice(pid5, 5) != 5) {
    printf("priority: could not set second child nice value\n");
    return 1;
  }

  close(done[1]);
  close(gate[0]);
  if (write(gate[1], start, sizeof(start)) != sizeof(start)) {
    printf("priority: failed to release children\n");
    return 1;
  }
  close(gate[1]);
  if (read(done[0], &order[0], 1) != 1 ||
      read(done[0], &order[1], 1) != 1) {
    printf("priority: failed to read completion order\n");
    return 1;
  }
  close(done[0]);

  if (wait(&status) < 0 || status != 0 || wait(&status) < 0 || status != 0) {
    printf("priority: child failed\n");
    return 1;
  }
  if (order[0] != '5' || order[1] != 'A') {
    printf("priority: expected nice +5 child before +10 child, got %c then %c\n",
           order[0], order[1]);
    return 1;
  }
  printf("priority: +5 child %d completed before +10 child %d\n", pid5, pid10);
  return 0;
}

int
main(int argc, char *argv[])
{
  if (argc == 2 && strcmp(argv[1], "priority") == 0) {
    int result = priority_test();
    exit(result);
  }

  if (startLogging() != 0)
    exit(1);

  int pid = fork();
  if (pid < 0) {
    stopLogging();
    exit(1);
  }
  if (pid == 0) {
    volatile uint64 checksum = 0;
    if (nice(getpid(), 10) != 10)
      exit(1);
    for (uint64 i = 0; i < 5000000; i++)
      checksum += i ^ (checksum >> 3);
    exit(checksum == 0);
  }

  if (wait(0) < 0) {
    stopLogging();
    exit(1);
  }
  stopLogging();
  exit(0);
}
