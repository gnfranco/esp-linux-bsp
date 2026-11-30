# ESP32-S31 vendor PHY reference (standalone, not Linux)

Use an existing pinned ESP-IDF with S31 support, source its export.sh, then
run the following **build-only** commands in a scratch copy of this project:

    idf.py --preview set-target esp32s31
    idf.py --preview build

Do not flash this project using the default IDF flash command on a board
containing the Linux BSP. Its bootloader/partition/app regions differ.
Require a verified independent recovery plan covering every written sector
(and any firmware persistence) before running it.

The official esp_phy_enable(PHY_MODEM_WIFI) path performs full PHY
calibration when calibration data storage is disabled. This may perform
RF activity during calibration; absence of association or scan is not proof
of RF silence. Execute only as a separate reference firmware, never beside
Linux or its modem owner. The probes perform register reads, not extra
slave transactions, and print snapshots after disabling PHY. They can still
perturb timing. The private bias symbol wrapper uses the observed RV32
one-argument calling convention and preserves a0; vendor has not published
a C prototype. Inspect actual link sites and ABI whenever updating archives.

Acceptance for a future reference run: exactly one call and one bias call,
expected full-calibration mode, successful return; all four timestamped
snapshots complete and monotonic; valid analog-window observations only
when gate and required clock mask are set. A CTRL1 data field after a
store is a command latch, not independent slave readback.
