/* SPDX-License-Identifier: Apache-2.0 */
#define _POSIX_C_SOURCE 200809L
#include "radio-osi-log.h"
#include <assert.h>
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

static wifi_osi_funcs_t w = { ._version = ESP_WIFI_OS_ADAPTER_VERSION };
static void through_v(const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    w._log_writev(3, "test", fmt, args);
    va_end(args);
}
static uint32_t timestamp(void) { return 7; }
static void *worker(void *arg)
{
    assert(pthread_setcancelstate(PTHREAD_CANCEL_DISABLE, NULL)==0);
    const char *name=arg;
    for (unsigned i=0;i<100;i++)
        w._log_write(3,"ignored","%s:%03u\n",name,i);
    return NULL;
}
static void expect_abort(int invalid)
{
    pid_t pid=fork();
    assert(pid>=0);
    if (!pid) {
        if (invalid) {
            w._log_write(1,"x",NULL);
        } else {
            int fd=open("/dev/full",O_WRONLY);
            assert(fd>=0);
            assert(dup2(fd,STDERR_FILENO)>=0);
            close(fd);
            w._log_write(1,"x","fail");
        }
        _exit(99);
    }
    int status;
    assert(waitpid(pid,&status,0)==pid);
    assert(WIFSIGNALED(status) && WTERMSIG(status)==SIGABRT);
}
int main(void)
{
    assert(pthread_setcancelstate(PTHREAD_CANCEL_DISABLE,NULL)==0);
    wifi_osi_funcs_t bad={._version=8};
    assert(!radio_osi_log_wire(NULL) && !radio_osi_log_wire(&bad));
    w._log_timestamp=timestamp;
    assert(radio_osi_log_wire(&w));
    assert(w._log_timestamp==timestamp && !radio_osi_log_wire(&w));
    int saved=dup(STDERR_FILENO); assert(saved>=0);
    FILE *f=tmpfile(); assert(f);
    assert(dup2(fileno(f),STDERR_FILENO)>=0);
    w._log_write(3,"ignored","P:%u ",17u);
    through_v("%s %.2f %lld","body",1.25,1234567890123LL);
    w._log_write(3,"ignored","\n");
    pthread_t a,b;
    assert(pthread_create(&a,NULL,worker,"A")==0);
    assert(pthread_create(&b,NULL,worker,"B")==0);
    assert(pthread_join(a,NULL)==0 && pthread_join(b,NULL)==0);
    assert(dup2(saved,STDERR_FILENO)>=0);close(saved);
    assert(fseek(f,0,SEEK_SET)==0);
    char line[128];
    assert(fgets(line,sizeof(line),f) && !strcmp(line,"P:17 body 1.25 1234567890123\n"));
    unsigned seen[2][100]={{0}};
    for(unsigned i=0;i<200;i++){
        assert(fgets(line,sizeof(line),f));
        assert(strlen(line)==6 && (line[0]=='A'||line[0]=='B') && line[1]==':' && line[5]=='\n');
        assert(line[2]>='0'&&line[2]<='9'&&line[3]>='0'&&line[3]<='9'&&line[4]>='0'&&line[4]<='9');
        unsigned n=(unsigned)(line[2]-'0')*100u+(unsigned)(line[3]-'0')*10u+(unsigned)(line[4]-'0');
        assert(n<100 && !seen[line[0]-'A'][n]++);
    }
    assert(!fgets(line,sizeof(line),f)); fclose(f);
    expect_abort(1); expect_abort(0);
    puts("S31_WIFI_OSI_LOG_HOST_PASS");
}
