#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
E=$HOME/source/esp32s31-bench/.venv/bin/esptool
PY=$HOME/source/esp32s31-bench/.venv/bin/python
tool(){ timeout --signal=INT --kill-after=10s 240s "$E" --chip esp32s31 --port /dev/ttyUSB0 --baud 921600 --after no-reset "$@"; }
free_uart(){ local rc=0; sudo -n fuser /dev/ttyUSB0 >/dev/null 2>&1 || rc=$?; test "$rc" = 1; }
verify(){ tool verify-flash --flash-mode keep --flash-freq keep --flash-size keep 0 "$1" > "$2" 2>&1 && grep -Fq 'Verification successful (digest matched)' "$2"; }
write_spans(){ local role=$1; tool write-flash --flash-mode keep --flash-freq keep --flash-size keep 0x2000 "$role-002000.bin" 0x8000 "$role-008000.bin" 0x10000 "$role-010000.bin"; }
free_uart
sha256sum -c BACKUP-SHA256SUMS
sha256sum -c PACKAGE-SHA256SUMS
"$PY" prepare-spans.py
sha256sum -c SPAN-SHA256SUMS
verify full-backup.bin before-verify.log
echo BASELINE_DIGEST_PASS
restore(){
    local rc=$?
    trap - EXIT INT TERM
    echo "RESTORING candidate_rc=$rc"
    free_uart || { echo UART_BUSY; exit 90; }
    sha256sum -c BACKUP-SHA256SUMS || exit 91
    sha256sum -c SPAN-SHA256SUMS || exit 91
    if ! write_spans rollback > restore-write.log 2>&1 || ! verify full-backup.bin restore-verify.log; then
        echo SPAN_RESTORE_FAILED_TRY_FULL
        tool write-flash --flash-mode keep --flash-freq keep --flash-size keep 0 full-backup.bin > restore-full-write.log 2>&1 || exit 92
        verify full-backup.bin restore-full-verify.log || exit 93
    fi
    echo RESTORE_FULL_16MIB_DIGEST_PASS
    if timeout --signal=INT --kill-after=10s 100s "$PY" -u probe-restored-reset.py restored > restored.log 2>&1 && "$PY" "$PWD/helpers/s31-native-wifi-f-only-20261127/screen-kernel-log.py" restored.log; then
        echo RESTORED_RUNTIME_PASS
    else
        echo RESTORED_RUNTIME_UNCONFIRMED; rc=97
    fi
    free_uart || exit 98
    echo UART_FREE
    echo "FINAL_STATUS=$rc"
    exit "$rc"
}
trap restore EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
write_spans candidate > candidate-write.log 2>&1
verify candidate-full.bin candidate-verify.log
echo CANDIDATE_FULL_DIGEST_PASS
r=0
timeout --signal=TERM --kill-after=5s 45s "$PY" -u capture-idf.py > reference-capture.log 2>&1 || r=$?
echo "CAPTURE_RC=$r"
free_uart
if verify candidate-full.bin candidate-post-verify.log; then echo CANDIDATE_NO_PERSISTENT_CHANGE; else echo CANDIDATE_CHANGED_OR_VERIFY_FAILED; fi
test "$r" -eq 0
"$PY" validate-reference.py reference.uart
