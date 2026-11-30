# ESP32-S31 RFPLL reference sequence
Standalone ESP-IDF reference; not Linux firmware. SDK commit
08e0d30a74ad0bfd5a34933142b80f45619ee410, ESP32-S31 ECO0.
The experiment observes existing power/clock/analog controller
registers around 13 linked calls in phy_rf_init. The assembly
wrappers preserve RV32 integer argument and result registers.
No added analog writes or slave transactions. Observations are
buffered until normal Wi-Fi API completion. No scan or association;
the official calibration may emit RF. This is diagnostic
instrumentation, not a production library.
The capture script is intentionally pinned to actual caller return
addresses in the tested ELF; if rebuilding relocates the calls,
inspect the linked disassembly before updating those pins.
Full 16 MiB rollback is required for the Linux bench.
See reference-stages.txt and the BSP vendor sequence document.
