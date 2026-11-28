#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# PINNED_HEADER_DIR CROSS_PREFIX NEW_OUTPUT_DIR. No vendor execution.
set -eu
test "$#" = 3
src=$(realpath "$(dirname "$0")")
h=$(realpath "$1")
p=$2
case "$p" in */*) p="$(realpath "$(dirname "$p")")/$(basename "$p")";; esac
bt="$h/components/bt/porting_btdm/controller/btdm_common/include"
test "$(git hash-object "$h/wifi_os_adapter.h")" = 0495a83c5c2a28516e4997a69b9f596de9a86a0c
test "$(git hash-object "$h/esp_coexist_adapter.h")" = 15e8ef7114fefeba8671c51a42f0e60ee9de0ec8
test "$(git hash-object "$bt/btdm_osal.h")" = 1975300b49b1a921eb29e6b2b2d9b79740cdb319
umask 077
mkdir "$3"
cd "$3"
ulimit -c 0
printf '#define CONFIG_IDF_TARGET_ESP32S31 1\n#define CONFIG_SOC_WIFI_HE_SUPPORT 1\n#define CONFIG_BT_CTRL_MULTI_LINK_ENABLED 1\n' > sdkconfig.h
for k in queue event sem task-time task log; do
    case "$k" in
    queue) extra="-Wl,--wrap=pthread_cond_wait";;
    task-time|task|log) extra="";;
    event) extra="-DRADIO_OSI_EVENT_TEST";;
    sem) extra="-Wl,--wrap=s31_sem_take,--wrap=s31_sem_close $src/../osi/osi-sem.c";;
    esac
    cc -std=c11 -O2 -Wall -Wextra -Werror -pedantic -pthread -I. -I"$h" "$src/radio-osi-$k.c" "$src/test-radio-osi-$k.c" $extra -o "$k-host"
    timeout 20s "./$k-host"
    if test "$k" = task-time; then timeout 20s "./$k-host" one; fi
    cc -std=c11 -O1 -g -Wall -Wextra -Werror -pthread -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -fno-pie -no-pie -I. -I"$h" "$src/radio-osi-$k.c" "$src/test-radio-osi-$k.c" $extra -o "$k-sanitized"
    ASAN_OPTIONS=detect_leaks=1 timeout 20s "./$k-sanitized"
    if test "$k" = task-time; then ASAN_OPTIONS=detect_leaks=1 timeout 20s "./$k-sanitized" one; fi
    "${p}gcc" -march=rv32imafc -mabi=ilp32f -std=c11 -O2 -Wall -Wextra -Werror -pthread -static -I. -I"$h" "$src/radio-osi-$k.c" "$src/test-radio-osi-$k.c" $extra -o "$k-rv32"
    echo "S31_WIFI_${k}_HOST_SANITIZED_RV32_BUILD_PASS"
done
printf '#include "wifi_os_adapter.h"\n' > fields.c
"${p}gcc" -march=rv32imafc -mabi=ilp32f -E -P -I. -I"$h" fields.c > fields.i
python3 - <<'PY'
from pathlib import Path
import re
s=Path("fields.i").read_text()
m=re.search(r"typedef struct wifi_osi_funcs_t\s*\{(.*?)\}\s*wifi_osi_funcs_t;",s,re.S)
assert m
fields=re.findall(r"\(\*\s*(_[a-zA-Z0-9_]+)\s*\)",m[1])
wired=set("""_malloc _free _malloc_internal _calloc_internal _zalloc_internal _realloc_internal _wifi_malloc _wifi_calloc _wifi_zalloc _wifi_realloc
_mutex_create _recursive_mutex_create _mutex_delete _mutex_lock _mutex_unlock
_queue_create _queue_delete _queue_send _queue_send_to_back _queue_send_to_front _queue_recv _queue_msg_waiting _wifi_create_queue _wifi_delete_queue
_task_delay _task_ms_to_tick _esp_timer_get_time _log_timestamp _log_write _log_writev
_task_create _task_create_pinned_to_core _task_delete _task_get_current_task _task_get_max_priority
_event_group_create _event_group_delete _event_group_set_bits _event_group_clear_bits _event_group_wait_bits
_semphr_create _semphr_delete _semphr_take _semphr_give _wifi_thread_semphr_get""".split())
assert len(fields)==len(set(fields))==126 and len(wired)==45 and wired<=set(fields),(len(fields),len(wired))
Path("osi-field-checks.inc").write_text("".join(f"    assert({'' if f in wired else '!'}w.{f});\n" for f in fields))
Path("osi-field-inventory.tsv").write_text("".join(f"{f}\t{'wired' if f in wired else 'unwired'}\n" for f in fields))
print("OSI_FIELD_INVENTORY",len(wired),len(fields)-len(wired))
PY
# Link the actual shared runtime service modules into one test executable.
set -- "$src/radio-ledger.c" "$src/radio-alloc.c" "$src/radio-osi-alloc.c" "$src/radio-osi-mutex.c" "$src/radio-osi-queue.c" "$src/radio-osi-event.c" "$src/radio-osi-sem.c" "$src/radio-osi-task-time.c" "$src/radio-osi-task.c" "$src/radio-osi-log.c" "$src/../osi/osi-sem.c" "$src/test-radio-osi-services.c"
cc -std=c11 -O2 -Wall -Wextra -Werror -pthread -I. -I"$h" -I"$bt" "$@" -o integrated-host
timeout 20s ./integrated-host
cc -std=c11 -O1 -g -Wall -Wextra -Werror -pthread -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -fno-pie -no-pie -I. -I"$h" -I"$bt" "$@" -o integrated-sanitized
ASAN_OPTIONS=detect_leaks=1 timeout 20s ./integrated-sanitized
"${p}gcc" -march=rv32imafc -mabi=ilp32f -std=c11 -O2 -Wall -Wextra -Werror -pthread -static -I. -I"$h" -I"$bt" "$@" -o integrated-rv32
for f in *-rv32; do
    "${p}readelf" -h -A "$f" > "$f.attributes"
    grep -q 'single-float ABI' "$f.attributes"
    grep -Fq 'Tag_RISCV_arch: "rv32i2p1_m2p0_a2p1_f2p2_c2p0_zicsr2p0_zmmul1p0_zca1p0_zcf1p0"' "$f.attributes"
done
sha256sum *-rv32 *-host *-sanitized *.attributes *.inc *.tsv sdkconfig.h > SHA256SUMS
sha256sum -c SHA256SUMS
echo S31_WIFI_OSI_SERVICES_REPRO_PASS
