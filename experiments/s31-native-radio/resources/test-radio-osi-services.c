/* SPDX-License-Identifier: Apache-2.0 */
/* Integration of thread-only callbacks into an unpublished table, no RF. */
#include "radio-osi-alloc.h"
#include "radio-osi-mutex.h"
#include "radio-osi-queue.h"
#include "radio-osi-event.h"
#include "radio-osi-sem.h"
#include "radio-osi-task-time.h"
#include "radio-osi-task.h"
#include "radio-osi-log.h"
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static size_t internal_live;
static int quote(void *ctx, enum radio_class cls, size_t n, size_t alignment, size_t *out)
{
    (void)ctx; (void)cls;
    if (n > SIZE_MAX - (alignment-1)) return -1;
    *out = (n+alignment-1)&~(alignment-1);
    return 0;
}
static void *acquire(void *ctx, enum radio_class cls, size_t n, size_t alignment, size_t charge)
{
    (void)ctx; (void)n;
    void *p=aligned_alloc(alignment,charge);
    if(p && cls==RADIO_INTERNAL_DMA) internal_live+=charge;
    return p;
}
static void release(void *ctx, enum radio_class cls, void *p, size_t charge)
{
    (void)ctx;
    if(cls==RADIO_INTERNAL_DMA) { assert(internal_live>=charge); internal_live-=charge; }
    free(p);
}

struct worker_context { wifi_osi_funcs_t *w; void *queue; void *handle; };
static void test_worker(void *arg)
{
    struct worker_context *c=arg;
    wifi_osi_funcs_t *w=c->w;
    assert(w->_task_get_current_task()==c->handle);
    w->_log_write(3,"worker","OSI worker: %u\n",1u);
    void *sem=w->_wifi_thread_semphr_get();
    assert(sem && w->_semphr_give(sem)==1 && w->_semphr_take(sem,0)==1);
    uint64_t item=UINT64_C(0xfeed1234);
    assert(w->_queue_send(c->queue,&item,0)==1);
    w->_task_delete(NULL);
    abort();
}

int main(void)
{
    assert(pthread_setcancelstate(PTHREAD_CANCEL_DISABLE,NULL)==0);
    wifi_osi_funcs_t w = { ._version=ESP_WIFI_OS_ADAPTER_VERSION, ._magic=ESP_WIFI_OS_ADAPTER_MAGIC };
    coex_adapter_funcs_t c = { ._version=COEX_ADAPTER_VERSION, ._magic=COEX_ADAPTER_MAGIC };
    assert(!radio_osi_wire_alloc(&w,&c));
    assert(!radio_osi_wire_mutex(&w));
    assert(radio_osi_queue_wire(&w,1000000));
    assert(radio_osi_wifi_queue_wire(&w));
    assert(radio_osi_task_time_wire(&w,1));
    assert(radio_osi_task_wire(&w,25,0,1));
    assert(radio_osi_log_wire(&w));
    assert(!radio_osi_event_wire(&w,1000000,NULL));
    assert(s31_radio_osi_sem_wire(&w,1000));
    assert(w._version==9 && (uint32_t)w._magic==UINT32_C(0xdeadbeaf));
    assert(c._version==2 && (uint32_t)c._magic==UINT32_C(0xdeadbeaf));
    /* Generated from the pinned, preprocessed S31 header; covers all fields. */
#include "osi-field-checks.inc"
    const struct radio_backend backend={NULL,quote,acquire,release};
    const size_t limits[RADIO_CLASS_COUNT]={4096,0,4096};
    assert(!radio_osi_open(&backend,limits,4096));
    void *pm=w._calloc_internal(1,68), *wd=w._calloc_internal(1,1560), *net=w._calloc_internal(1,332);
    assert(pm && wd && net);
    for (size_t i=0;i<68;i++) assert(!((unsigned char*)pm)[i]);
    for (size_t i=0;i<1560;i++) assert(!((unsigned char*)wd)[i]);
    for (size_t i=0;i<332;i++) assert(!((unsigned char*)net)[i]);
    void *m=w._recursive_mutex_create(), *q=w._queue_create(2,sizeof(unsigned));
    void *e=w._event_group_create(), *s=w._semphr_create(1,0);
    assert(m && q && e && s);
    assert(w._mutex_lock(m)==1 && w._mutex_lock(m)==1);
    unsigned value=42, got=0;
    assert(w._queue_send(q,&value,0)==1 && w._queue_msg_waiting(q)==1);
    assert(w._semphr_give(s)==1 && w._semphr_take(s,0)==1);
    assert(w._event_group_set_bits(e,1)==1);
    assert(w._event_group_wait_bits(e,1,1,1,0)==1);
    assert(w._event_group_clear_bits(e,1)==0);
    assert(w._queue_recv(q,&got,0)==1 && got==42);
    assert(w._mutex_unlock(m)==1 && w._mutex_unlock(m)==1);
    w._semphr_delete(s);w._event_group_delete(e);w._queue_delete(q);w._mutex_delete(m);
    w._free(net);w._free(wd);w._free(pm);
    assert(internal_live==0);
    assert(!w._wifi_create_queue(-1,8) && !w._wifi_create_queue(200,0));
    void *wrapper=w._wifi_create_queue(200,8);
    assert(wrapper && internal_live>=1600);
    void *words[2];
    memcpy(words,wrapper,sizeof(words));
    assert(words[0] && words[1] && words[0]!=wrapper && words[1]!=wrapper);
    uint64_t item, received;
    for (unsigned i=0;i<200;i++) {
        item=UINT64_C(0x1234000000000000)+i;
        assert(w._queue_send(words[0],&item,0)==1);
    }
    assert(w._queue_msg_waiting(words[0])==200);
    assert(!w._queue_send(words[0],&item,0));
    for (unsigned i=0;i<200;i++) {
        assert(w._queue_recv(words[0],&received,0)==1);
        assert(received==UINT64_C(0x1234000000000000)+i);
    }
    struct worker_context ctx={&w,words[0],NULL};
    void (*fn)(void *)=test_worker;
    void *raw;
    _Static_assert(sizeof(fn)==sizeof(raw),"task entry pointer ABI");
    memcpy(&raw,&fn,sizeof(raw));
    assert(w._task_create(raw,"worker",65536,&ctx,23,&ctx.handle)==1);
    int64_t deadline=w._esp_timer_get_time()+5000000;
    while (!radio_osi_task_quiescent()) {
        assert(w._esp_timer_get_time()<deadline);
        w._task_delay(1);
    }
    assert(w._queue_recv(words[0],&received,0)==1 && received==UINT64_C(0xfeed1234));
    void *old=words[0];
    w._wifi_delete_queue(wrapper);
    assert(internal_live==0 && !w._queue_recv(old,&received,0));
    /* Real internal allocation exhaustion, not a general-heap fallback. */
    void *held=w._calloc_internal(1,3900);
    assert(held && !w._wifi_create_queue(200,8));
    w._free(held);
    assert(internal_live==0);
    int64_t start=w._esp_timer_get_time();
    assert(w._task_ms_to_tick(3)==3);
    w._task_delay(3);
    assert(w._esp_timer_get_time()-start>=3000);
    assert(!radio_osi_faulted() && !radio_osi_mutex_faulted() && !s31_radio_osi_sem_faulted());
    assert(!radio_osi_close());
    puts("S31_WIFI_UNPUBLISHED_OSI_SERVICES_PASS");
    return 0;
}
