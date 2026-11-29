/* SPDX-License-Identifier: Apache-2.0 */
#define _POSIX_C_SOURCE 200809L
#include "radio-phy-service.h"

#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

static void no_cancel(void)
{
    if (pthread_setcancelstate(PTHREAD_CANCEL_DISABLE, NULL))
        _exit(98);
}

static void expect_abort(void (*test)(void))
{
    pid_t child = fork();
    assert(child >= 0);
    if (!child) {
        test();
        _exit(99);
    }
    int status;
    assert(waitpid(child, &status, 0) == child);
    assert(WIFSIGNALED(status) && WTERMSIG(status) == SIGABRT);
}

static void read_clock(void)
{
    (void)rtc_clk_xtal_freq_get();
}

static void recurse(void)
{
    radio_phy_critical_enter();
    radio_phy_critical_enter();
}

static void *foreign_exit(void *unused)
{
    (void)unused;
    no_cancel();
    radio_phy_critical_exit();
    return NULL;
}

static void wrong_owner(void)
{
    pthread_t thread;
    radio_phy_critical_enter();
    if (pthread_create(&thread, NULL, foreign_exit, NULL) || pthread_join(thread, NULL))
        _exit(98);
}

static void *abandon(void *unused)
{
    (void)unused;
    no_cancel();
    radio_phy_critical_enter();
    return NULL;
}

static void owner_died(void)
{
    pthread_t thread;
    if (pthread_create(&thread, NULL, abandon, NULL) || pthread_join(thread, NULL))
        _exit(98);
    radio_phy_critical_enter();
}

static unsigned count;
static void *increment(void *unused)
{
    (void)unused;
    no_cancel();
    for (unsigned i = 0; i < 10000; ++i) {
        radio_phy_critical_enter();
        ++count;
        radio_phy_critical_exit();
    }
    return NULL;
}

static void test_log(void)
{
    static char buffer[1024];
    assert(setvbuf(stderr, buffer, _IOFBF, sizeof(buffer)) == 0);
    int saved = dup(STDERR_FILENO);
    FILE *capture = tmpfile();
    assert(saved >= 0 && capture);
    assert(dup2(fileno(capture), STDERR_FILENO) >= 0);
    const char expected[] = "PHY 1234567890123 1.25\n";
    assert(phy_printf("%s %lld %.2f\n", "PHY", 1234567890123LL, 1.25) ==
           (int)sizeof(expected) - 1);
    char actual[sizeof(expected)];
    assert(pread(fileno(capture), actual, sizeof(actual), 0) ==
           (ssize_t)sizeof(expected) - 1);
    assert(memcmp(expected, actual, sizeof(expected) - 1) == 0);
    assert(phy_printf("%s", "") == 0);
    assert(phy_printf(NULL) < 0 && errno == EINVAL);

    int full = open("/dev/full", O_WRONLY);
    assert(full >= 0 && dup2(full, STDERR_FILENO) >= 0);
    assert(phy_printf("flush failure") < 0 && errno == ENOSPC);
    assert(phy_printf("%02048d", 1) < 0 && errno == ENOSPC);
    assert(dup2(saved, STDERR_FILENO) >= 0);
    clearerr(stderr);
    close(full);
    close(saved);
    fclose(capture);
}

int main(void)
{
    no_cancel();
    expect_abort(read_clock);
    assert(!radio_phy_clock_init(0));
    assert(!radio_phy_clock_init(40));
    assert(!radio_phy_clock_init(26000000));
    expect_abort(read_clock);
    assert(radio_phy_clock_init(40000000));
    assert(!radio_phy_clock_init(40000000));
    assert(!radio_phy_clock_init(39999999));
    assert(rtc_clk_xtal_freq_get() == 40);

    expect_abort(radio_phy_critical_exit);
    expect_abort(recurse);
    expect_abort(wrong_owner);
    expect_abort(owner_died);
    pthread_t thread;
    assert(pthread_create(&thread, NULL, increment, NULL) == 0);
    increment(NULL);
    assert(pthread_join(thread, NULL) == 0 && count == 20000);
    test_log();
    puts("S31_PHY_SERVICES_HOST_PASS");
}
