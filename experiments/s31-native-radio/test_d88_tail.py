#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the exact RX window sampler, geometry check and D88 reporter."""
from pathlib import Path
import subprocess
import sys
import tempfile

from validate_d88_tail import validate

root = Path(sys.argv[1]) / "drivers/soc"
source = (root / "esp32s31-wifi-irq.c").read_text()


def section(first, last):
    start = source.index(first)
    return source[start:source.index(last, start)]


geometry = (root / "esp32s31-wifi-rx-dma.h").read_text()
defines = "\n".join(line for line in geometry.splitlines()
                    if line.startswith("#define S31_RX_DMA_"))
model = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;

#define dma_rmb() (++barriers)
#define READ_ONCE(value) (*(const volatile u8 *)&(value))
#define dev_info(dev, ...) do { (void)(dev); printf(__VA_ARGS__); } while (0)

static unsigned int barriers;
struct device_stub { void *dev; };
struct s31_rc_trial { struct device_stub *p; };
"""
main = r"""
int main(void)
{
    u8 dma[S31_RX_DMA_BYTES] = {};
    struct s31_mac_rx_window w = {};
    struct device_stub device = {};
    struct s31_rc_trial rc = {.p = &device};

    memset(dma, 0x80, S31_RX_DMA_DESC_BYTES);
    for (unsigned int i = 0; i < S31_RX_DMA_COUNT; i++) {
        u8 *buf = dma + S31_RX_DMA_DESC_BYTES + i * S31_RX_DMA_BUF_SIZE;

        memset(buf, 0xff, S31_MAC_RX_WINDOW_BYTES);
    }
    s31_worker_mac_rx_window_sample(&w.before, dma);
    assert(w.before.desc[0] == 0x80);
    for (unsigned int i = 0; i < S31_RX_DMA_COUNT; i++) {
        u8 *buf = dma + S31_RX_DMA_DESC_BYTES + i * S31_RX_DMA_BUF_SIZE;

        assert(w.before.data[i][127] == 0xff);
        assert(w.before.tail_nonzero[i] == 0);
        for (unsigned int j = S31_MAC_RX_WINDOW_BYTES; j < S31_RX_DMA_BUF_SIZE; j++) {
            buf[j] = 0x80;
            s31_worker_mac_rx_window_sample(&w.after[0], dma);
            for (unsigned int k = 0; k < S31_RX_DMA_COUNT; k++)
                assert(w.after[0].tail_nonzero[k] == (i == k));
            buf[j] = 0;
        }
    }

    u8 *buf = dma + S31_RX_DMA_DESC_BYTES;
    const unsigned int size = S31_RX_DMA_BUF_SIZE;
    const unsigned int prefix = S31_MAC_RX_WINDOW_BYTES;

    buf[3 * size + prefix] = 1;
    s31_worker_mac_rx_window_sample(&w.before, dma);
    buf[size + prefix] = 1;
    memset(buf + 2 * size + prefix, 1, size - prefix);
    s31_worker_mac_rx_window_sample(&w.after[0], dma);
    buf[size + prefix] = 0;
    buf[2 * size - 1] = 1;
    buf[3 * size - 1] = 0;
    s31_worker_mac_rx_window_sample(&w.after[1], dma);

    assert(barriers == 4 + S31_RX_DMA_COUNT * (size - prefix));
    assert(s31_worker_mac_rx_window_geometry(&w));
    w.after[1].data[0][127] ^= 1;
    assert(!s31_worker_mac_rx_window_geometry(&w));
    w.after[1].data[0][127] ^= 1;
    w.after[1].desc[0] ^= 1;
    assert(!s31_worker_mac_rx_window_geometry(&w));
    w.after[1].desc[0] ^= 1;
    s31_worker_mac_rx_window_report_tail(&rc, &w);
}
"""

with tempfile.TemporaryDirectory(prefix="s31-d88-") as tmp:
    path = Path(tmp)
    (path / "test.c").write_text(
        model + defines + "\n"
        + section("#define S31_MAC_RX_WINDOW_BYTES", "enum s31_rx_phy_phase")
        + "struct s31_mac_rx_window { struct s31_mac_rx_window_sample before, after[2]; };\n"
        + section("static void s31_worker_mac_rx_window_sample(",
                  "static unsigned int s31_worker_mac_rx_window_report(")
        + section("static void s31_worker_mac_rx_window_report_tail(",
                  "static noinline int s31_worker_mac_rx_window_trial(")
        + main
    )
    subprocess.run(["cc", "-std=gnu11", "-Wall", "-Wextra", "-Werror",
                    "-O2", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                    "-no-pie", str(path / "test.c"), "-o", str(path / "test")], check=True)
    records = subprocess.check_output([str(path / "test")], text=True).splitlines()

prefix_row = "S31_MAC_RX_WINDOW_BYTES index=3 offset=96 before=" + "0" * 64 + " after=" + "0" * 64
summary = ("S31_MAC_RX_WINDOW outcome=observed stage=complete evidence=no-frame-evidence "
           "changed_ctrl=0 changed_buffers=0 hold_us=200000 elapsed_us=201000 "
           "disabled_verified=1 analog_restored=1 pinned=1")
assert validate("\n".join([prefix_row, *records, summary])) == [
    (0, 0, 0), (0, 1, 1), (0, 2088, 2087), (1, 1, 1),
]
for bad in (
        [prefix_row, *records[:-1], summary],
        [prefix_row, *records, records[-1], summary],
        [prefix_row, records[1], records[0], *records[2:], summary],
        [records[0], prefix_row, *records[1:], summary],
        [prefix_row, *records[:-1], summary, records[-1]],
        [prefix_row, *records[:-1], records[-1].replace("before=1", "before=2089"), summary],
        [prefix_row, *records[:-1], records[-1].replace("inconclusive", "observed-nonzero"), summary],
        [prefix_row, *records[:-1], records[-1] + " extra", summary],
        [prefix_row, *records, summary.replace("outcome=observed", "outcome=failed")],
):
    try:
        validate("\n".join(bad))
    except RuntimeError:
        continue
    raise AssertionError(f"accepted malformed D88 evidence: {bad}")
print("S31_D88_TAIL_MODEL_PASS")
