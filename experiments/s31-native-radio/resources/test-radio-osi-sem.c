/* SPDX-License-Identifier: Apache-2.0 */
#define _POSIX_C_SOURCE 200809L
#include "radio-osi-sem.h"
#include "../osi/osi-sem.h"

#include <assert.h>
#include <pthread.h>
#include <semaphore.h>
#include <time.h>

/* Host test links with --wrap=s31_sem_take and --wrap=s31_sem_close. */
static wifi_osi_funcs_t adapter = { ._version = ESP_WIFI_OS_ADAPTER_VERSION };
static sem_t borrowed, resume_take, published, exit_owner, tls_closed;
static bool observe_close;
static void *tls_handle;

enum s31_sem_result __real_s31_sem_take(s31_sem *, uint32_t);
enum s31_sem_result __real_s31_sem_close(s31_sem *);

enum s31_sem_result __wrap_s31_sem_take(s31_sem *sem, uint32_t ticks)
{
    if (ticks == S31_SEM_FOREVER) {
        assert(sem_post(&borrowed) == 0);
        assert(sem_wait(&resume_take) == 0);
    }
    return __real_s31_sem_take(sem, ticks);
}

enum s31_sem_result __wrap_s31_sem_close(s31_sem *sem)
{
    enum s31_sem_result result = __real_s31_sem_close(sem);

    if (observe_close)
        assert(sem_post(&tls_closed) == 0);
    return result;
}

static int64_t monotonic_ns(void)
{
    struct timespec now;

    assert(clock_gettime(CLOCK_MONOTONIC, &now) == 0);
    return (int64_t)now.tv_sec * 1000000000 + now.tv_nsec;
}

static void disable_cancellation(void)
{
    assert(pthread_setcancelstate(PTHREAD_CANCEL_DISABLE, NULL) == 0);
}

struct take_call {
    void *handle;
    int32_t result;
};

static void *take_forever(void *arg)
{
    struct take_call *call = arg;

    disable_cancellation();
    call->result = adapter._semphr_take(call->handle, OSI_FUNCS_TIME_BLOCKING);
    return NULL;
}

static void *tls_owner(void *arg)
{
    (void)arg;
    disable_cancellation();
    tls_handle = adapter._wifi_thread_semphr_get();
    assert(tls_handle);
    assert(adapter._wifi_thread_semphr_get() == tls_handle);
    assert(adapter._semphr_take(tls_handle, 0) == 0);
    assert(adapter._semphr_give(tls_handle) == 1);
    assert(adapter._semphr_give(tls_handle) == 0);
    assert(adapter._semphr_take(tls_handle, 0) == 1);
    assert(sem_post(&published) == 0);
    assert(sem_wait(&exit_owner) == 0);
    assert(adapter._wifi_thread_semphr_get() == tls_handle);
    return NULL;
}

static void *check_other_tls(void *arg)
{
    disable_cancellation();
    void *handle = adapter._wifi_thread_semphr_get();

    assert(handle && handle != arg);
    assert(adapter._wifi_thread_semphr_get() == handle);
    return NULL;
}

static void test_counts_and_timeout(void)
{
    void *handle = adapter._semphr_create(2, 1);
    assert(handle);
    assert(adapter._semphr_give(handle) == 1);
    assert(adapter._semphr_give(handle) == 0);
    assert(adapter._semphr_take(handle, 0) == 1);
    assert(adapter._semphr_take(handle, 0) == 1);
    assert(adapter._semphr_take(handle, 0) == 0);
    int64_t start = monotonic_ns();
    assert(adapter._semphr_take(handle, 20) == 0);
    assert(monotonic_ns() - start >= 20000000);
    adapter._semphr_delete(handle);
}

static void test_capacity(void)
{
    void *handles[32];

    for (unsigned i = 0; i < 32; ++i) {
        handles[i] = adapter._semphr_create(1, 0);
        assert(handles[i]);
        for (unsigned j = 0; j < i; ++j)
            assert(handles[i] != handles[j]);
    }
    assert(!adapter._semphr_create(1, 0));
    for (unsigned i = 0; i < 32; ++i)
        adapter._semphr_delete(handles[i]);
}

static void test_busy_delete(void)
{
    pthread_t borrower;
    struct take_call call = { .handle = adapter._semphr_create(1, 0) };

    assert(call.handle);
    assert(pthread_create(&borrower, NULL, take_forever, &call) == 0);
    assert(sem_wait(&borrowed) == 0);
    adapter._semphr_delete(call.handle);
    assert(s31_radio_osi_sem_faulted());
    assert(adapter._semphr_give(call.handle) == 1);
    assert(sem_post(&resume_take) == 0);
    assert(pthread_join(borrower, NULL) == 0);
    assert(call.result == 1);
    adapter._semphr_delete(call.handle);

    void *replacement = adapter._semphr_create(1, 0);
    assert(replacement && replacement != call.handle);
    assert(adapter._semphr_give(call.handle) == 0);
    assert(adapter._semphr_take(call.handle, 0) == 0);
    adapter._semphr_delete(call.handle);
    assert(adapter._semphr_give(replacement) == 1);
    assert(adapter._semphr_take(replacement, 0) == 1);
    adapter._semphr_delete(replacement);
}

static void test_tls_teardown(void)
{
    pthread_t owner, other, borrower;
    assert(pthread_create(&owner, NULL, tls_owner, NULL) == 0);
    assert(sem_wait(&published) == 0);
    assert(pthread_create(&other, NULL, check_other_tls, tls_handle) == 0);
    assert(pthread_join(other, NULL) == 0);

    adapter._semphr_delete(tls_handle);
    assert(adapter._semphr_give(tls_handle) == 1);
    assert(adapter._semphr_take(tls_handle, 0) == 1);
    struct take_call call = { .handle = tls_handle };
    assert(pthread_create(&borrower, NULL, take_forever, &call) == 0);
    assert(sem_wait(&borrowed) == 0);
    observe_close = true;
    assert(sem_post(&exit_owner) == 0);
    assert(sem_wait(&tls_closed) == 0);
    assert(adapter._semphr_give(tls_handle) == 0);
    assert(sem_post(&resume_take) == 0);
    assert(pthread_join(borrower, NULL) == 0);
    assert(call.result == 0);
    assert(pthread_join(owner, NULL) == 0);
    observe_close = false;
    assert(adapter._semphr_give(tls_handle) == 0);
    test_capacity();
}

int main(void)
{
    sem_t *gates[] = { &borrowed, &resume_take, &published, &exit_owner,
                       &tls_closed };
    wifi_osi_funcs_t unused = {0};

    disable_cancellation();
    for (unsigned i = 0; i < sizeof(gates) / sizeof(*gates); ++i)
        assert(sem_init(gates[i], 0, 0) == 0);

    assert(!s31_radio_osi_sem_wire(&adapter, 0));
    assert(!adapter._semphr_create);
    assert(s31_radio_osi_sem_wire(&adapter, 1000));
    assert(!s31_radio_osi_sem_wire(&unused, 2000));
    assert(!unused._semphr_create);
    assert(adapter._version == ESP_WIFI_OS_ADAPTER_VERSION);
    test_counts_and_timeout();
    test_capacity();
    assert(!s31_radio_osi_sem_faulted());
    test_busy_delete();
    test_tls_teardown();

    for (unsigned i = 0; i < sizeof(gates) / sizeof(*gates); ++i)
        assert(sem_destroy(gates[i]) == 0);
    return 0;
}
