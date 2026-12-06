#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
iw=/usr/sbin/iw
ip=/usr/sbin/ip
managed=wlp6s0
mon=s31mon
created=0
mjob=
cleanup() {
    local rc=$?
    trap - EXIT INT TERM
    if [ -n "${mjob:-}" ] && [ -f monitor.pid ]; then
        local pid
        pid=$(sudo -n cat monitor.pid || true)
        if [[ "$pid" =~ ^[0-9]+$ ]] && [ "$(sudo -n cat "/proc/$pid/comm" 2>/dev/null || true)" = tcpdump ]; then
            sudo -n kill -INT "$pid" || true
        fi
        wait "$mjob" || true
        beacons=$(grep -c "2442 MHz.*Beacon" monitor-reference.log || true)
        printf "reference_beacons=%s\n" "$beacons" > monitor-summary.log
        if [ "$beacons" -lt 3 ] || ! grep -Fxq "0 packets dropped by kernel" monitor-reference.log; then
            rc=99
        fi
    fi
    if [ "$created" = 1 ]; then
        sudo -n "$iw" dev "$mon" del || rc=99
    fi
    sudo -n "$iw" dev "$managed" link > monitor-after.log || rc=99
    grep -q 'freq: 2442' monitor-after.log || rc=99
    date --iso-8601=ns > bench-end-time
    echo "$rc" > bench-exit-status
    exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
sudo -n "$iw" dev "$managed" link > managed-before.log
grep -q 'freq: 2442' managed-before.log
bssid=$(awk '/^Connected to/{print $3; exit}' managed-before.log)
[[ "$bssid" =~ ^([[:xdigit:]]{2}:){5}[[:xdigit:]]{2}$ ]]
! sudo -n "$iw" dev "$mon" info >/dev/null 2>&1
sudo -n "$iw" dev "$managed" interface add "$mon" type monitor
created=1
sudo -n "$ip" link set "$mon" up
filter="type mgt subtype beacon and wlan addr3 $bssid"
sudo -n timeout 12s tcpdump -n -e -l -s64 -i "$mon" -c 3 "$filter" > monitor-before.log 2>&1
grep -q '2442 MHz' monitor-before.log
sudo -n sh -c 'echo $$ > "$1"; shift; exec tcpdump "$@"' sh "$PWD/monitor.pid" -n -e -l -s64 -i "$mon" "$filter" > monitor-reference.log 2>&1 &
mjob=$!
sleep 1
grep -q 'Beacon' monitor-reference.log
date --iso-8601=ns > bench-start-time
bash bench.sh > bench-run.log 2>&1
