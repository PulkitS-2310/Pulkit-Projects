/*
 * journal.c -- Checkpoint 3: three-stage metadata journaling pipeline
 * COM S 3520 Project 2 (Fall 2026)
 *
 * Three FIFO buffers feed exactly one worker per stage. Queue mutexes
 * protect only ring indices and entries; capacity and disk-completion waits
 * never hold them. Each worker finishes its disk writes before waiting for
 * downstream space, allowing all three stages to make progress concurrently.
 * FIFO handoffs and one worker per stage preserve admission/completion order.
 * Separate stage completion semaphores prevent one worker consuming another
 * stage's signals. Posts made inside issue_* calls are retained, so immediate
 * and asynchronous callbacks use the same path without flags or polling.
 */
#include <errno.h>
#include <pthread.h>
#include <semaphore.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "journal.h"

typedef struct {
    int ids[BUFFER_SIZE];
    int head, tail;
    sem_t empty, full, mutex;
} request_queue;

static request_queue queues[3];
static sem_t initial_done, commit_done, checkpoint_done;

/* EINTR does not acquire a token. Retry it; never bypass a phase barrier
 * on another semaphore error. */
static void wait_token(sem_t *sem) {
    while (sem_wait(sem) == -1) {
        if (errno == EINTR) continue;
        perror("journal: sem_wait");
        abort();
    }
}

static void post_token(sem_t *sem) {
    if (sem_post(sem) == -1) {
        perror("journal: sem_post");
        abort();
    }
}

static void init_sem(sem_t *sem, unsigned value) {
    if (sem_init(sem, 0, value) == -1) {
        perror("journal: sem_init");
        abort();
    }
}

/* Only worker handoffs report full output buffers. A successful trywait
 * already reserves the slot: do not wait for a second token afterward. */
static void enqueue(request_queue *q, int id, int report_full) {
    if (report_full) {
        int result;
        do {
            result = sem_trywait(&q->empty);
        } while (result == -1 && errno == EINTR);
        if (result == -1) {
            if (errno != EAGAIN) {
                perror("journal: sem_trywait");
                abort();
            }
            puts("thread stuck because of full buffer");
            wait_token(&q->empty);
        }
    } else {
        wait_token(&q->empty);
    }
    wait_token(&q->mutex);
    q->ids[q->tail] = id;
    q->tail = (q->tail + 1) % BUFFER_SIZE;
    post_token(&q->mutex);
    post_token(&q->full);
}

static int dequeue(request_queue *q) {
    wait_token(&q->full);
    wait_token(&q->mutex);
    int id = q->ids[q->head];
    q->head = (q->head + 1) % BUFFER_SIZE;
    post_token(&q->mutex);
    /* The request is now owned by the worker, outside the input queue. */
    post_token(&q->empty);
    return id;
}

static void *initial_worker(void *unused) {
    (void)unused;
    for (;;) {
        int id = dequeue(&queues[0]);
        issue_write_data(id);
        issue_journal_txb(id);
        issue_journal_bitmap(id);
        issue_journal_inode(id);
        for (int i = 0; i < 4; i++) wait_token(&initial_done);
        enqueue(&queues[1], id, 1);
    }
    return NULL;
}

static void *commit_worker(void *unused) {
    (void)unused;
    for (;;) {
        int id = dequeue(&queues[1]);
        issue_journal_txe(id);
        wait_token(&commit_done);
        enqueue(&queues[2], id, 1);
    }
    return NULL;
}

static void *checkpoint_worker(void *unused) {
    (void)unused;
    for (;;) {
        int id = dequeue(&queues[2]);
        issue_write_bitmap(id);
        issue_write_inode(id);
        for (int i = 0; i < 2; i++) wait_token(&checkpoint_done);
        write_complete(id);
    }
    return NULL;
}

static void start_worker(void *(*worker)(void *)) {
    pthread_t thread;
    int err = pthread_create(&thread, NULL, worker, NULL);
    if (!err) err = pthread_detach(thread);
    if (err) {
        fprintf(stderr, "journal: worker startup: %s\n", strerror(err));
        abort();
    }
}

/* Called once before requests. Initialize everything before workers start. */
void init_journal(void) {
    for (int i = 0; i < 3; i++) {
        queues[i].head = queues[i].tail = 0;
        init_sem(&queues[i].empty, BUFFER_SIZE);
        init_sem(&queues[i].full, 0);
        init_sem(&queues[i].mutex, 1);
    }
    init_sem(&initial_done, 0);
    init_sem(&commit_done, 0);
    init_sem(&checkpoint_done, 0);
    start_worker(initial_worker);
    start_worker(commit_worker);
    start_worker(checkpoint_worker);
}

void request_write(int write_id) {
    enqueue(&queues[0], write_id, 0);
}

/* Each stage has only one active request. Callbacks need no queue locks
 * or per-ID state; each issued write posts exactly one token to its stage. */
void journal_txb_complete(int write_id) {
    (void)write_id;
    post_token(&initial_done);
}

void journal_bitmap_complete(int write_id) {
    (void)write_id;
    post_token(&initial_done);
}

void journal_inode_complete(int write_id) {
    (void)write_id;
    post_token(&initial_done);
}

void write_data_complete(int write_id) {
    (void)write_id;
    post_token(&initial_done);
}

void journal_txe_complete(int write_id) {
    (void)write_id;
    post_token(&commit_done);
}

void write_bitmap_complete(int write_id) {
    (void)write_id;
    post_token(&checkpoint_done);
}

void write_inode_complete(int write_id) {
    (void)write_id;
    post_token(&checkpoint_done);
}
