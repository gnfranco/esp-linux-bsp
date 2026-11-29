#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify factory address provenance privately; never print address bytes."""
import hashlib
import pathlib
import re
import subprocess
import sys

REV = "08e0d30a74ad0bfd5a34933142b80f45619ee410"
TABLE = "components/efuse/esp32s31/esp_efuse_table.c"
REG = "components/soc/esp32s31/register/soc/efuse_reg.h"
CAP = "components/soc/esp32s31/include/soc/soc_caps.h"
API = "components/esp_hw_support/mac_addr.c"
PINS = {
    TABLE: "ba605dda067a285c6f70fdfb459d8d31be11e16345e6a20ea4d1b5c3104fde86",
    REG: "1a2556233a93cce4f44a6888c9b54b8bc6fcf8a7cc7baaafdc1b9afe1b12843f",
    CAP: "dd35a8ca319bb5c438df8a9e9b113c7b1c937cf516e0d755f8c798bbe34d7a71",
    API: "f506709b328e050f1be8a63f7a30c739df6b3a471ad065e1590ecf492e217ea8",
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def valid(mac):
    return len(mac) == 6 and any(mac) and not mac[0] & 3


def eth_from_factory(mac):
    require(valid(mac), "factory address invalid")
    b = bytearray(mac)
    b[5] = (b[5] + 1) & 255
    b[0] |= 2
    return bytes(b)


def parse_mac(s):
    return bytes.fromhex(s.replace(":", ""))


def verify(rom, linux):
    found = {parse_mac(x) for x in re.findall(
        r"(?im)^\s*MAC:\s*([0-9a-f:]{17})\s*$", rom)}
    require(len(found) == 1, "ROM MAC absent or inconsistent")
    pairs = re.findall(r"Ethernet MAC ([0-9a-f:]{17}) \(eFuse factory ([0-9a-f:]{17})\)", linux, re.I)
    require(len(pairs) == 1, "Linux MAC provenance absent or ambiguous")
    eth, factory = map(parse_mac, pairs[0])
    require(valid(factory) and found == {factory}, "factory source mismatch")
    require(eth == eth_from_factory(factory), "Ethernet derivation mismatch")
    require(any(x in linux.splitlines() for x in (eth.hex(":"), eth.hex(":") + " RC 0")),
            "live Ethernet MAC mismatch")
    require("S31_FACTORY_MAC_LINUX_PASS" in linux.splitlines() and
            "RESTORED_RUNTIME_PASS" in linux.splitlines(), "target profile failed")
    return factory


def main(repo, evidence):
    src = {}
    for path, digest in PINS.items():
        raw = subprocess.check_output(["git", "-C", str(repo), "show", REV + ":" + path])
        require(hashlib.sha256(raw).hexdigest() == digest, "source pin " + path)
        src[path] = raw.decode()
    block = re.search(r"static const esp_efuse_desc_t MAC\[\] = \{(.*?)\};",
                      src[TABLE], re.S)[1]
    require(re.findall(r"EFUSE_BLK1,\s*(\d+),\s*8", block) ==
            ["40", "32", "24", "16", "8", "0"], "factory descriptor ordering")
    for literal in ("EFUSE_RD_MAC_SYS0_REG (DR_REG_EFUSE_BASE + 0x50)",
                    "EFUSE_RD_MAC_SYS1_REG (DR_REG_EFUSE_BASE + 0x54)",
                    "EFUSE_MAC_0 : RO; bitpos: [31:0]",
                    "EFUSE_MAC_1 : RO; bitpos: [15:0]"):
        require(literal in src[REG], "read-only register layout")
    require(re.search(r"#define\s+SOC_IEEE802154_SUPPORTED\s+1", src[CAP]), "802.15.4 cap")
    require("return insert_mac_ext_into_mac(mac);" in src[API] and
            "memcpy(&mac[5], mac_tmp, 3);" in src[API], "EUI64 path")
    print("S31_FACTORY_MAC_SOURCE_PINS_PASS 4/4")
    print("Use explicit six-byte eFuse fields for Wi-Fi, not an EUI64-shaped generic helper.")
    rom = (evidence / "rom-mac.log").read_text()
    linux = (evidence / "runtime.log").read_text()
    factory = verify(rom, linux)
    require((evidence / "rom-mac.bin").read_bytes() == factory and
            (evidence / "factory-mac.bin").read_bytes() == factory, "private byte capture mismatch")
    print("S31_FACTORY_MAC_TWO_SOURCES_MATCH bytes=6")
    # Mutation tests use synthetic addresses; never print actual hardware address.
    r = "MAC: 10:11:12:13:14:15\nMAC: 10:11:12:13:14:15\n"
    l = ("Ethernet MAC 12:11:12:13:14:16 (eFuse factory 10:11:12:13:14:15)\n"
         "12:11:12:13:14:16\nS31_FACTORY_MAC_LINUX_PASS\nRESTORED_RUNTIME_PASS\n")
    require(verify(r, l) == bytes.fromhex("101112131415"), "synthetic positive")
    for a, b in ((r.replace(":15", ":17"), l),
                 (r, l.replace("12:11:12:13:14:16", "12:11:12:13:14:17")),
                 (r, l.replace("RESTORED_RUNTIME_PASS", "FAIL")),
                 (r + "MAC: 10:11:12:13:14:17\n", l),
                 (r.replace("10:", "11:"), l.replace("10:", "11:"))):
        try:
            verify(a, b)
        except ValueError:
            continue
        raise ValueError("negative accepted")
    print("S31_FACTORY_MAC_NEGATIVE_TESTS_PASS 5/5")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: wifi-factory-mac-audit.py SDK_GIT_REPO PRIVATE_EVIDENCE_DIR")
    main(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]))
