/* SPDX-License-Identifier: Apache-2.0 */
#include "radio-osi-sem.h"
#include "../osi/osi-sem.h"

#include <pthread.h>
#include <stdlib.h>

_Static_assert(ESP_WIFI_OS_ADAPTER_VERSION == 9, "WiFi OS adapter v9 required");

enum { SLOT_BITS = 5, SLOT_COUNT = 1 << SLOT_BITS };

struct sem_slot {
    s31_sem *sem;
    uintptr_t generation;
    unsigned borrowers;
    bool tls_owned;
    bool retiring;
};

static pthread_mutex_t guard = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t drained = PTHREAD_COND_INITIALIZER;
static struct sem_slot slots[SLOT_COUNT];
static pthread_key_t thread_key;
static uint32_t tick_hz;
static bool fault;

/* Caller holds guard. Generation zero is reserved, and generations never wrap. */
static struct sem_slot *lookup(void *handle)
{
    uintptr_t token = (uintptr_t)handle;
    struct sem_slot *slot = &slots[token & (SLOT_COUNT - 1)];

    if (!slot->sem || slot->generation != (token >> SLOT_BITS))
        return NULL;
    return slot;
}

static void *create_locked(uint32_t capacity, uint32_t initial, bool tls_owned)
{
    if (!capacity || initial > capacity) {
        fault = true;
        return NULL;
    }
    for (unsigned i = 0; i < SLOT_COUNT; ++i) {
        struct sem_slot *slot = &slots[i];

        if (slot->sem || slot->generation == (UINTPTR_MAX >> SLOT_BITS))
            continue;
        if (s31_sem_create(capacity, initial, tick_hz, &slot->sem) != S31_SEM_OK) {
            fault = true;
            return NULL;
        }
        ++slot->generation;
        slot->tls_owned = tls_owned;
        slot->retiring = false;
        return (void *)((slot->generation << SLOT_BITS) | i);
    }
    return NULL;
}

static void *sem_create(uint32_t capacity, uint32_t initial)
{
    pthread_mutex_lock(&guard);
    void *handle = create_locked(capacity, initial, false);
    pthread_mutex_unlock(&guard);
    return handle;
}

/* Caller holds guard and has excluded all borrowers. */
static void destroy_locked(struct sem_slot *slot)
{
    if (s31_sem_destroy(slot->sem) != S31_SEM_OK) {
        fault = true;
        slot->retiring = true; /* quarantine; never reuse partly destroyed primitive */
        return;
    }
    slot->sem = NULL;
}

static void sem_delete(void *handle)
{
    pthread_mutex_lock(&guard);
    struct sem_slot *slot = lookup(handle);
    if (!slot || slot->retiring || slot->tls_owned || slot->borrowers) {
        fault = true;
    } else {
        slot->retiring = true;
        if (s31_sem_close(slot->sem) != S31_SEM_OK)
            fault = true;
        else
            destroy_locked(slot);
    }
    pthread_mutex_unlock(&guard);
}

static struct sem_slot *borrow(void *handle)
{
    pthread_mutex_lock(&guard);
    struct sem_slot *slot = lookup(handle);
    if (!slot) {
        fault = true;
    } else if (slot->retiring) {
        slot = NULL;
    } else if (slot->borrowers == (unsigned)-1) {
        fault = true;
        slot = NULL;
    } else {
        ++slot->borrowers;
    }
    pthread_mutex_unlock(&guard);
    return slot;
}

static int32_t release(struct sem_slot *slot, enum s31_sem_result result)
{
    pthread_mutex_lock(&guard);
    if (result == S31_SEM_SYSTEM || result == S31_SEM_INVALID)
        fault = true;
    if (--slot->borrowers == 0 && slot->retiring)
        pthread_cond_broadcast(&drained);
    pthread_mutex_unlock(&guard);
    return result == S31_SEM_OK;
}

static int32_t sem_take(void *handle, uint32_t ticks)
{
    struct sem_slot *slot = borrow(handle);
    return slot ? release(slot, s31_sem_take(slot->sem, ticks)) : 0;
}

static int32_t sem_give(void *handle)
{
    struct sem_slot *slot = borrow(handle);
    return slot ? release(slot, s31_sem_give(slot->sem)) : 0;
}

static void thread_sem_destroy(void *handle)
{
    pthread_mutex_lock(&guard);
    struct sem_slot *slot = lookup(handle);

    if (!slot || !slot->tls_owned || slot->retiring) {
        fault = true;
        pthread_mutex_unlock(&guard);
        return;
    }
    slot->retiring = true;
    if (s31_sem_close(slot->sem) != S31_SEM_OK)
        abort(); /* cannot safely drain if close failed */
    while (slot->borrowers)
        if (pthread_cond_wait(&drained, &guard))
            abort();
    destroy_locked(slot);
    pthread_mutex_unlock(&guard);
}

static void *thread_sem_get(void)
{
    void *handle = pthread_getspecific(thread_key);
    if (handle)
        return handle;

    pthread_mutex_lock(&guard);
    handle = create_locked(1, 0, true);
    pthread_mutex_unlock(&guard);
    if (handle && pthread_setspecific(thread_key, handle)) {
        pthread_mutex_lock(&guard);
        fault = true;
        pthread_mutex_unlock(&guard);
        thread_sem_destroy(handle);
        return NULL;
    }
    return handle;
}

bool s31_radio_osi_sem_wire(wifi_osi_funcs_t *adapter, uint32_t hz)
{
    if (!adapter || adapter->_version != ESP_WIFI_OS_ADAPTER_VERSION || !hz || hz > UINT32_C(1000000000))
        return false;

    pthread_mutex_lock(&guard);
    if (tick_hz) {
        pthread_mutex_unlock(&guard);
        return false;
    }
    if (pthread_key_create(&thread_key, thread_sem_destroy)) {
        fault = true;
        pthread_mutex_unlock(&guard);
        return false;
    }

    tick_hz = hz;
    adapter->_semphr_create = sem_create;
    adapter->_semphr_delete = sem_delete;
    adapter->_semphr_take = sem_take;
    adapter->_semphr_give = sem_give;
    adapter->_wifi_thread_semphr_get = thread_sem_get;
    pthread_mutex_unlock(&guard);
    return true;
}

bool s31_radio_osi_sem_faulted(void)
{
    pthread_mutex_lock(&guard);
    bool result = fault;
    pthread_mutex_unlock(&guard);
    return result;
}
