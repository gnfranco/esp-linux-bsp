#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline shutdown contract audit: no MMIO or target invocation."""
import hashlib
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path.home() / "deps/s31-research/wifi-first-20261127"
PINS = {
    "codex-phy-entry-02/supervisor/closure.o": "e62a60970c29473554ea709030bdf8d88e954f50b270d16fc5876b48d812c7a1",
    "nonrom-sources/components/esp_phy/src/phy_init.c": "8743914fc5303075f04a926f4fe64465c9fdb4d903800594d620e1536bde901d",
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def function(disassembly, name):
    lines = disassembly.splitlines()
    start = next(i for i, line in enumerate(lines)
                 if re.match(r"^[0-9a-f]+ <" + re.escape(name) + r">:$", line))
    end = next((i for i in range(start + 1, len(lines))
                if lines[i].startswith("Disassembly of section") or
                re.match(r"^[0-9a-f]+ <(?!\.L)[^>]+>:$", lines[i])), len(lines))
    return "\n".join(lines[start:end])


def calls(text):
    return re.findall(r"R_RISCV_CALL(?:_PLT)?\s+([^\s]+)", text)


def verify(dis, caller):
    close = function(dis, "phy_close_rf")
    hop = function(dis, "phy_wait_freq_hw_hop_done")
    wait = function(dis, "phy_wait_freq_set_busy_new")
    tsens = function(dis, "phy_xpd_tsens")
    require(calls(close) == ["phy_tsens_temp_read", "phy_i2c_enter_critical",
                             "phy_dis_hw_set_freq", "phy_xpd_rf_new",
                             "phy_bbpll_cal", "phy_i2c_writeReg",
                             "phy_i2c_writeReg", "phy_i2c_exit_critical"],
            "unexpected close call graph")
    require(calls(tsens) == ["phy_set_tsens_power"], "TSENS graph")
    require(calls(hop) == ["phy_wait_freq_set_busy_new"], "hop call graph")
    ops = re.findall(r"(?m)^\s*[0-9a-f]+:\s+[0-9a-f]+\s+([a-z][a-z0-9.]*)\s*(.*)$", wait)
    require([x[0] for x in ops] == ["lui", "lw", "li", "lui", "lw", "ret"],
            "unexpected wait instructions")
    require([re.sub(r"\s+#.*", "", x[1]).strip() for x in ops] ==
            ["a5,0x2010e", "a5,-2048(a5)", "a0,0", "a5,0x20100", "a5,48(a5)", ""],
            "unexpected wait operands")
    disable = caller[caller.index("void esp_phy_disable("):caller.index("void IRAM_ATTR esp_wifi_bt_power_domain_on(")]
    order = ["phy_close_rf();", "phy_xpd_tsens();", "phy_wait_freq_hw_hop_done();",
             "esp_phy_common_clock_disable();"]
    require([disable.index(x) for x in order] == sorted(disable.index(x) for x in order),
            "SDK shutdown sequence")
    print("S31_PHY_SHUTDOWN_SOURCE_AUDIT_PASS")
    print("HOP_HELPER: two MMIO reads, constant zero return, no software polling")
    print("HOP_READS: 0x2010d800 0x20100030")
    print("RF_QUIESCENCE_NOT_ESTABLISHED; VENDOR_EXECUTION_ALLOWED=false")


def main():
    for path, digest in PINS.items():
        require(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest,
                "pin " + path)
    tool = pathlib.Path.home() / "toolchains/s31-linux-kernel-gcc-14.1.1/bin/riscv64-esp-linux-musl-objdump"
    dis = subprocess.check_output([str(tool), "-dr", str(ROOT / next(iter(PINS)))], text=True)
    caller = (ROOT / list(PINS)[1]).read_text()
    verify(dis, caller)
    # Detect accidental acceptance of a changed read, extra call or missing SDK step.
    for bad_dis, bad_caller in (
        (dis.replace("a5,-2048(a5)", "a5,-2044(a5)"), caller),
        (dis.replace("R_RISCV_CALL\tphy_wait_freq_set_busy_new", "R_RISCV_CALL\twrong_hop"), caller),
        (dis, caller.replace("phy_wait_freq_hw_hop_done();", "wrong_hop();")),
    ):
        try:
            verify(bad_dis, bad_caller)
        except (ValueError, StopIteration):
            continue
        raise ValueError("negative test accepted")
    print("S31_PHY_SHUTDOWN_NEGATIVE_TESTS_PASS 3/3")


if __name__ == "__main__":
    main()
