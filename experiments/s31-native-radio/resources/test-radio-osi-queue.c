/* SPDX-License-Identifier: Apache-2.0 */
#define _POSIX_C_SOURCE 200809L

#include "radio-osi-queue.h"

#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <semaphore.h>
#include <signal.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static wifi_osi_funcs_t ops;
static sem_t *wait_entered;

/* Link with --wrap=pthread_cond_wait to synchronize the busy-delete test. */
int __real_pthread_cond_wait(pthread_cond_t *, pthread_mutex_t *);
int __wrap_pthread_cond_wait(pthread_cond_t *, pthread_mutex_t *);

int __wrap_pthread_cond_wait(pthread_cond_t *cond, pthread_mutex_t *mutex)
{
    if (wait_entered)
        assert(sem_post(wait_entered) == 0);
    return __real_pthread_cond_wait(cond, mutex);
}

static void disable_cancellation(void)
{
    assert(pthread_setcancelstate(PTHREAD_CANCEL_DISABLE, NULL) == 0);
}

static void *produce(void *queue)
{
    disable_cancellation();
    for (int i = 0; i < 10000; ++i)
        assert(ops._queue_send(queue, &i, UINT32_MAX) == 1);
    return NULL;
}

static void *receive_one(void *queue)
{
    disable_cancellation();
    int value;
    assert(ops._queue_recv(queue, &value, UINT32_MAX) == 1);
    return NULL;
}

static void test_busy_delete(void)
{
    pid_t pid = fork();
    assert(pid >= 0);
    if (pid == 0) {
        const struct rlimit no_core = {0, 0};
        assert(setrlimit(RLIMIT_CORE, &no_core) == 0);
        void *queue = ops._queue_create(1, sizeof(int));
        sem_t entered;
        pthread_t receiver;
        assert(queue);
        assert(sem_init(&entered, 0, 0) == 0);
        wait_entered = &entered;
        assert(pthread_create(&receiver, NULL, receive_one, queue) == 0);
        int rc;
        do {
            rc = sem_wait(&entered);
        } while (rc == -1 && errno == EINTR);
        if (rc != 0)
            _exit(2);
        ops._queue_delete(queue);
        _exit(1);
    }

    int status;
    assert(waitpid(pid, &status, 0) == pid);
    assert(WIFSIGNALED(status) && WTERMSIG(status) == SIGABRT);
}

static int64_t monotonic_ns(void)
{
    struct timespec now;
    assert(clock_gettime(CLOCK_MONOTONIC, &now) == 0);
    return (int64_t)now.tv_sec * INT64_C(1000000000) + now.tv_nsec;
}

int main(void)
{
    disable_cancellation();
    assert(!radio_osi_queue_wire(&ops, 1));
    ops._version = ESP_WIFI_OS_ADAPTER_VERSION;
    assert(!radio_osi_queue_wire(&ops, 0));
    assert(radio_osi_queue_wire(&ops, UINT64_C(10000000)));
    assert(!radio_osi_queue_wire(&ops, 1));
    assert(!ops._queue_send_from_isr && !ops._wifi_create_queue && !ops._wifi_delete_queue);
    assert(!ops._queue_create(0, sizeof(int)));

    void *queue = ops._queue_create(3, sizeof(int));
    assert(queue);
    int value = 1;
    assert(ops._queue_recv(queue, &value, 0) == 0 && value == 1);
    assert(ops._queue_send(queue, &value, 0) == 1);
    value = 2;
    assert(ops._queue_send_to_back(queue, &value, 0) == 1);
    assert(ops._queue_recv(queue, &value, 0) == 1 && value == 1);
    value = 3;
    assert(ops._queue_send(queue, &value, 0) == 1);
    value = 4;
    assert(ops._queue_send_to_front(queue, &value, 0) == 1);
    assert(ops._queue_msg_waiting(queue) == 3);
    assert(ops._queue_send(queue, &value, 0) == 0);

    int64_t start = monotonic_ns();
    assert(ops._queue_send_to_front(queue, &value, 2) == 0);
    assert(monotonic_ns() - start >= INT64_C(20000000));

    assert(ops._queue_recv(queue, &value, 0) == 1 && value == 4);
    assert(ops._queue_recv(queue, &value, 0) == 1 && value == 2);
    value = 5;
    assert(ops._queue_send(queue, &value, 0) == 1);
    assert(ops._queue_recv(queue, &value, 0) == 1 && value == 3);
    assert(ops._queue_recv(queue, &value, 0) == 1 && value == 5);
    start = monotonic_ns();
    assert(ops._queue_recv(queue, &value, 2) == 0);
    assert(monotonic_ns() - start >= INT64_C(20000000));
    assert(ops._queue_msg_waiting(queue) == 0);

    pthread_t producer;
    assert(pthread_create(&producer, NULL, produce, queue) == 0);
    for (int i = 0; i < 10000; ++i)
        assert(ops._queue_recv(queue, &value, UINT32_MAX) == 1 && value == i);
    assert(pthread_join(producer, NULL) == 0);
    assert(ops._queue_msg_waiting(queue) == 0);

    ops._queue_delete(queue);
    void *replacement = ops._queue_create(1, 0);
    assert(replacement && replacement != queue);
    assert(ops._queue_send(queue, &value, UINT32_MAX) == 0);
    assert(ops._queue_recv(queue, &value, UINT32_MAX) == 0);
    assert(ops._queue_msg_waiting(queue) == 0);
    assert(ops._queue_msg_waiting(NULL) == 0);
    ops._queue_delete(queue);
    assert(ops._queue_send(replacement, NULL, 0) == 1);
    assert(ops._queue_msg_waiting(replacement) == 1);
    assert(ops._queue_recv(replacement, NULL, 0) == 1);
    ops._queue_delete(replacement);
    assert(!ops._queue_create(RADIO_OSI_QUEUE_MAX_BYTES, 1));
    void *slots[RADIO_OSI_QUEUE_MAX_QUEUES];
    for (unsigned i=0;i<RADIO_OSI_QUEUE_MAX_QUEUES;++i) { slots[i]=ops._queue_create(1,1); assert(slots[i]); }
    assert(!ops._queue_create(1,1));
    for (unsigned i=0;i<RADIO_OSI_QUEUE_MAX_QUEUES;++i) ops._queue_delete(slots[i]);
    test_busy_delete();
    return 0;
}
