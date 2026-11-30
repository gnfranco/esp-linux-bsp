# ESP32-S31 vendor PBUS readback reference (2026-11-30)

Standalone ESP-IDF 6.2 reference derived from vendor-phy-oracle-rfpll. Pinned IDF checkout 08e0d30a and ECO0 ROM ELF release 20260528. Use only on the dedicated bench with verified full 16 MiB backup and exclusive serial ownership. The observer adds no PBUS or analog writes; the official Wi-Fi start/stop initialization executes the vendor calibration sequence without association or scan. It observes 14 FE words twice before and after the vendor PBUS clear while the RF/clock contract holds.

The capture parser pins the direct call-site return addresses to the built ELF; re-audit them if the linked image changes. It reports 12 requested fields but the selector-5 banks share one readback field. An observation pass is not proof of reversible override storage.

Qualified ELF SHA256 c83ec5159bec4ecb5fa1389f066ac4d34f2dbe636e455e77ae685a73d007f98d; app fddc7f23f8d241a2267d6ea1b78989163e4e5c2a35c10e8524fb1fdc7308dbaa. Private Orion reference capture oracle.log 7cf341f17e41760a775064a4ef2437b00d88490ad4710d0f2191851994102a8e; UART fd6c7ae6db364bcd9a467b8894b1658d1ef105371c5c247ba27506b2c2e30ce9. See NATIVE-WIFI-VENDOR-SEQUENCE-20261129.md for the physical results and limitations.
