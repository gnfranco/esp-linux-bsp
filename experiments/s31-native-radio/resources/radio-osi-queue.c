/* SPDX-License-Identifier: Apache-2.0 */
#define _POSIX_C_SOURCE 200809L

#include "radio-osi-queue.h"

#include <errno.h>
#include <pthread.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

struct queue {
    struct queue *next;
    uintptr_t generation;
    pthread_cond_t readable;
    pthread_cond_t writable;
    uint32_t capacity;
    uint32_t item_size;
    uint32_t head;
    uint32_t count;
    size_t waiters;
    unsigned char items[];
};

/* The registry lock also protects queue state. Only condition waits can
 * release it while an operation still holds a queue pointer.
 */
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static struct queue *queues;
static uintptr_t generation;
static uint64_t tick_ns;
static size_t allocated_bytes;
static unsigned live_queues;

static struct queue **lookup(void *handle)
{
    struct queue **entry = &queues;
    while (*entry && (*entry)->generation != (uintptr_t)handle)
        entry = &(*entry)->next;
    return entry;
}

static void *queue_create(uint32_t capacity, uint32_t item_size)
{
    if (!capacity || (item_size && capacity > (SIZE_MAX - sizeof(struct queue)) / item_size))
        return NULL;

    size_t bytes = sizeof(struct queue) + (size_t)capacity * item_size;
    pthread_mutex_lock(&lock);
    if (live_queues >= RADIO_OSI_QUEUE_MAX_QUEUES ||
        bytes > RADIO_OSI_QUEUE_MAX_BYTES - allocated_bytes ||
        generation == UINTPTR_MAX) {
        pthread_mutex_unlock(&lock);
        return NULL;
    }
    struct queue *q = calloc(1, bytes);
    if (!q) {
        pthread_mutex_unlock(&lock);
        return NULL;
    }

    pthread_condattr_t attr;
    if (pthread_condattr_init(&attr) != 0) {
        free(q);
        pthread_mutex_unlock(&lock);
        return NULL;
    }

    int rc = pthread_condattr_setclock(&attr, CLOCK_MONOTONIC);
    if (rc == 0)
        rc = pthread_cond_init(&q->readable, &attr);
    if (rc == 0) {
        rc = pthread_cond_init(&q->writable, &attr);
        if (rc != 0)
            pthread_cond_destroy(&q->readable);
    }
    pthread_condattr_destroy(&attr);
    if (rc != 0) {
        free(q);
        pthread_mutex_unlock(&lock);
        return NULL;
    }

    allocated_bytes += bytes;
    ++live_queues;
    q->capacity = capacity;
    q->item_size = item_size;
    q->generation = ++generation;
    q->next = queues;
    queues = q;
    void *handle = (void *)q->generation;
    pthread_mutex_unlock(&lock);
    return handle;
}

static void queue_delete(void *handle)
{
    pthread_mutex_lock(&lock);
    struct queue **entry = lookup(handle);
    struct queue *q = *entry;
    if (q) {
        if (q->waiters)
            abort();
        *entry = q->next;
        pthread_cond_destroy(&q->writable);
        pthread_cond_destroy(&q->readable);
        allocated_bytes -= sizeof(*q) + (size_t)q->capacity * q->item_size;
        --live_queues;
        free(q);
    }
    pthread_mutex_unlock(&lock);
}

static bool deadline_after(uint32_t ticks, struct timespec *deadline)
{
    const uint64_t ns_per_second = UINT64_C(1000000000);
    uint64_t duration;
    if (__builtin_mul_overflow(tick_ns, ticks, &duration) ||
        clock_gettime(CLOCK_MONOTONIC, deadline) != 0)
        return false;

    uint64_t ns = (uint64_t)deadline->tv_nsec + duration % ns_per_second;
    uint64_t seconds = duration / ns_per_second + ns / ns_per_second;
    deadline->tv_nsec = (long)(ns % ns_per_second);
    return !__builtin_add_overflow(deadline->tv_sec, seconds, &deadline->tv_sec);
}

enum operation { SEND_BACK, SEND_FRONT, RECEIVE };

static int32_t transfer(void *handle, void *item, uint32_t ticks, enum operation op)
{
    pthread_mutex_lock(&lock);
    struct queue *q = *lookup(handle);
    int32_t result = 0;
    if (!q || (!item && q->item_size))
        goto done;

    bool receive = op == RECEIVE;
    if (receive ? q->count == 0 : q->count == q->capacity) {
        struct timespec deadline;
        if (!ticks || (ticks != UINT32_MAX && !deadline_after(ticks, &deadline)))
            goto done;

        pthread_cond_t *ready = receive ? &q->readable : &q->writable;
        if (q->waiters == SIZE_MAX)
            goto done;
        ++q->waiters;
        int rc;
        do {
            rc = ticks == UINT32_MAX ? pthread_cond_wait(ready, &lock)
                                     : pthread_cond_timedwait(ready, &lock, &deadline);
        } while (rc == 0 && (receive ? q->count == 0 : q->count == q->capacity));
        --q->waiters;
        if ((rc != 0 && rc != ETIMEDOUT) ||
            (receive ? q->count == 0 : q->count == q->capacity))
            goto done;
    }

    uint32_t slot = q->head;
    if (receive) {
        q->head = (slot + 1) % q->capacity;
        --q->count;
        if (q->item_size)
            memcpy(item, q->items + (size_t)slot * q->item_size, q->item_size);
        pthread_cond_signal(&q->writable);
    } else {
        if (op == SEND_FRONT) {
            slot = slot ? slot - 1 : q->capacity - 1;
            q->head = slot;
        } else {
            slot = (uint32_t)(((uint64_t)slot + q->count) % q->capacity);
        }
        if (q->item_size)
            memcpy(q->items + (size_t)slot * q->item_size, item, q->item_size);
        ++q->count;
        pthread_cond_signal(&q->readable);
    }
    result = 1;

done:
    pthread_mutex_unlock(&lock);
    return result;
}

static int32_t queue_send_back(void *handle, void *item, uint32_t ticks)
{
    return transfer(handle, item, ticks, SEND_BACK);
}

static int32_t queue_send_front(void *handle, void *item, uint32_t ticks)
{
    return transfer(handle, item, ticks, SEND_FRONT);
}

static int32_t queue_recv(void *handle, void *item, uint32_t ticks)
{
    return transfer(handle, item, ticks, RECEIVE);
}

static uint32_t queue_count(void *handle)
{
    pthread_mutex_lock(&lock);
    struct queue *q = *lookup(handle);
    uint32_t count = q ? q->count : 0;
    pthread_mutex_unlock(&lock);
    return count;
}

bool radio_osi_queue_wire(wifi_osi_funcs_t *ops, uint64_t duration_ns)
{
    if (!ops || ops->_version != ESP_WIFI_OS_ADAPTER_VERSION || !duration_ns || duration_ns > UINT64_C(1000000000))
        return false;

    pthread_mutex_lock(&lock);
    bool compatible = !tick_ns || tick_ns == duration_ns;
    if (compatible)
        tick_ns = duration_ns;
    pthread_mutex_unlock(&lock);
    if (!compatible)
        return false;

    ops->_queue_create = queue_create;
    ops->_queue_delete = queue_delete;
    ops->_queue_send = queue_send_back;
    ops->_queue_send_to_back = queue_send_back;
    ops->_queue_send_to_front = queue_send_front;
    ops->_queue_recv = queue_recv;
    ops->_queue_msg_waiting = queue_count;
    return true;
}
