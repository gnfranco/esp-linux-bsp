#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Decode D68 v1 snapshots, including partial diagnostic captures."""
import argparse
import json
import re
from pathlib import Path

PATTERN = re.compile(
    r"S31_RX_PHY_SNAPSHOT v=1 generation=([0-9]+) attempt=([0-9]+)"
    r" phase=(PRE|POST_RX|POST_WINDOW) ns=(-?[0-9]+) valid=([0-9a-f]{5})"
    r" reason=([a-z-]+) lock=LOCK_UNKNOWN"
    r" raw=([0-9a-f]{8}(?:/[0-9a-f]{8}){16})"
)
WORDS = (
    (0x2070401c, "PMU_HP_ACTIVE_HP_CK_POWER_REG"),
    (0x20704184, "PMU_RF_PWC_REG"),
    (0x207041c8, "PMU_CLK_STATE0_REG"),
    (0x207041cc, "PMU_CLK_STATE1_REG"),
    (0x207041d0, "PMU_CLK_STATE2_REG"),
    (0x207041d4, "PMU_CLK_STATE3_REG"),
    (0x20704208, "PMU_ANA_PERI_PWR_CTRL_REG"),
    (0x20109c04, "MODEM_SYSCON_CLK_CONF_REG"),
    (0x20109c0c, "MODEM_SYSCON_CLK_CONF_POWER_ST_REG"),
    (0x20109c14, "MODEM_SYSCON_CLK_CONF1_REG"),
    (0x2010f018, "MODEM_LPCON_CLK_CONF_REG"),
    (0x2010f020, "MODEM_LPCON_CLK_CONF_POWER_ST_REG"),
    (0x2010f800, "I2C_ANA_MST_I2C_CTRL_REG(0)"),
    (0x2010f804, "I2C_ANA_MST_I2C_CTRL_REG(1)"),
    (0x2010f818, "I2C_ANA_MST_ANA_CONF0_REG"),
    (0x2010f81c, "I2C_ANA_MST_ANA_CONF1_REG"),
    (0x2010f820, "I2C_ANA_MST_ANA_CONF2_REG"),
)
FIELDS = {
    2: (("STABLE_XPD_XTAL_STATE", 1, 1),
        ("PMU_ICG_MODEM_SWITCH_STATE", 20, 1),
        ("PMU_ICG_MODEM_CODE_STATE", 21, 2),
        ("PMU_ANA_I2C_ISO_EN_STATE", 26, 1),
        ("PMU_ANA_I2C_RETENTION_STATE", 27, 1),
        ("PMU_ANA_XPD_BB_I2C_STATE", 28, 1)),
    5: (("STABLE_XPD_PLL_STATE", 16, 4), ("PMU_ICG_GLOBAL_PLL_STATE", 20, 4)),
    6: (("XPD_PERIF_I2C", 30, 1), ("RSTB_PERIF_I2C", 31, 1)),
    9: (("CLK_FE_DAC_EN", 21, 1), ("CLK_FE_ADC_EN", 20, 1)),
    10: (("CLK_I2C_MST_EN", 2, 1), ("CLK_COEX_EN", 1, 1),
         ("CLK_WIFIPWR_EN", 0, 1), ("CLK_LP_TIMER_EN", 3, 1)),
    12: (("BUSY", 25, 1),),
    13: (("BUSY", 25, 1),),
    14: (("ANA_STATUS0", 24, 8),),
    15: (("ANA_STATUS1", 24, 8),),
    16: (("ANA_STATUS2", 24, 8),),
}


def decode(log):
    snapshots = []
    for line in log.splitlines():
        if "S31_RX_PHY_SNAPSHOT " not in line:
            continue
        row = PATTERN.search(line)
        if not row:
            raise ValueError(f"Malformed D68 snapshot: {line}")
        generation, attempt, phase, ns, valid, reason, values = row.groups()
        mask = int(valid, 16)
        raw = [int(x, 16) for x in values.split("/")]
        items = []
        for i, ((address, symbol), word) in enumerate(zip(WORDS, raw)):
            observed = bool(mask & (1 << i))
            items.append({
                "address": f"0x{address:08x}",
                "symbol": symbol,
                "raw": f"0x{word:08x}",
                "valid": observed,
                "decoded_fields": {
                    name: (word >> shift) & ((1 << width) - 1)
                    for name, shift, width in FIELDS.get(i, ())
                } if observed else {},
            })
        snapshots.append({
            "version": 1, "generation": int(generation), "attempt": int(attempt),
            "phase": phase, "timestamp_ns": int(ns), "valid_mask": valid,
            "reason": reason, "lock": "LOCK_UNKNOWN", "registers": items,
        })
    if not snapshots:
        raise ValueError("No D68 snapshots found")
    return snapshots


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    print(json.dumps(decode(args.log.read_text()), indent=2))


if __name__ == "__main__":
    main()
