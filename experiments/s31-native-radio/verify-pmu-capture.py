#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate captured boot evidence only, not a live driver/rebind test."""
import pathlib
import re
import sys

def require(test, detail):
    if not test:
        raise SystemExit(detail)

require(len(sys.argv) == 3, "usage: verify-pmu-capture.py RAW_UART PROBE_LOG")
raw = pathlib.Path(sys.argv[1]).read_bytes().decode(errors="replace").replace("\r", "")
log = pathlib.Path(sys.argv[2]).read_text()
prefix = r"(?m)^\[\s*[0-9.]+\] esp32s31-wifi-irq 20704000\.wifi-irq: "
def get(pattern):
    lines = re.findall(prefix + pattern, raw)
    require(len(lines) == 1, "missing or ambiguous evidence: " + pattern)
    return lines[0]

require(get(r"mac source=120 virq=(\d+) slot=(\d+) physical_masked=1$") == ("14", "20"), "MAC mapping")
require(get(r"pwr source=122 virq=(\d+) slot=(\d+) physical_masked=1$") == ("15", "21"), "PWR mapping")
require(get(r"modem-clock-snapshot bus=(\d) conf=0x([0-9a-f]{2}) apb=1 reset=0 source_gate=1 source_sel=0 pll=0 xtal=1$") == ("1", "25"), "HP clock policy")
pmu = get(r"modem-pmu active=([0-9a-f]{8}) pwr=([0-9a-f]{8}) top=([0-9a-f]{8}) main=([0-9a-f]{8}) state=([0-9a-f]{8}) clk0=([0-9a-f]{8}) clk3=([0-9a-f]{8})$")
active,pwr,top,main,*_ = (int(x,16) for x in pmu)
require(not active & ((1<<27)|(1<<30)) and pwr&0x3f==top&0x3f==0x1c and main not in (0,0xffffffff),"PMU policy")
require(get(r"modem-window-date sys=([0-9a-f]{8}) lp=([0-9a-f]{8})$") == ("02508080","02508150"),"date identity")
windows=get(r"modem-window-snapshot clk0=([0-9a-f]{8}) clk1=([0-9a-f]{8}) sys_icg=([0-9a-f]{8}) lp_clk=([0-9a-f]{8}) lp_icg=([0-9a-f]{8})$")
for irq,src in ((14,120),(15,122)):
    require(re.search(rf"(?m)^\s*{irq}:\s+0\s+0\s+esp-intmtx {src} Level\s+20704000\.wifi-irq\s*$",log),f"IRQ {irq} count")
require("riscv32" in log.splitlines() and "0-1" in log.splitlines() and " / cramfs ro" in log,"runtime profile")
require(not re.search(r"(?im)^(?:\[.*?\]\s*)?(?:BUG:|Oops:|Kernel panic|Unable to handle kernel|WARNING: CPU:|soft lockup|rcu:.*stall)",raw),"fault in captured boot")
print("PMU",pmu)
print("MODEM_WINDOWS",windows)
print("S31_MODEM_WINDOW_BOOT_CAPTURE_PASS")
print("Live test exited early: stale sysfs node name; rebind and post-boot resampling NOT tested.")
