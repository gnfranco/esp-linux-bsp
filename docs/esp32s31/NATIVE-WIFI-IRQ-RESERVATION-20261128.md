# S31 Wi-Fi physical masked IRQ reservation (2026-11-28)

Continuation of NATIVE-WIFI-IRQ-REGRESSION-20261128.md.
Kernel branch experiment/s31-native-wifi-irq-broker, commit
50e74e7a0a9eb4fae9e8379e88e0f29f44699464.
GPT-6.2-Astra medium completed the diagnostic implementation, exit 0.
Supervisor restricted the readback to two-hart configuration, checked
diff/checkpatch, compiled full XIP kernel and both DTBs. Standard
irq_get_irqchip_state(MASKED) verifies exact effective-CPU INTMTX route,
absence of route in the other window, parent slot, and both CLIC IE
bits. Descriptor lock serializes with affinity changes. Query has no
write side effects. IRQF_NO_AUTOEN remains mandatory; no enable path.

## Build and DTB correction

Private wifi-reserve-kbuild-01, based on previously validated build.
CONFIG_ESP32S31_WIFI_IRQ=y; common source DT remains disabled.
Full Kbuild status 0; XIP 4302604 bytes, SHA256
be29e964cbb01c2c560bd9ad25dc11fdfc07f6c3d3a28a9ae3224c501547df0d.
Private wifi-reserve-bench-01 artifact manifest.
BSDIFF40 against previous regression image, 90210 bytes SHA256
3f907442182a2683d534969ad59d293dca9ece4671d1d6d1a4a71bfd79fad357;
verified reconstruction on Orion.
First bench DTB from plain kernel DT plus enabled wifi-irq node,
SHA256 9bc144d0dda65fa47dc9e974c49e206eef91fa02fd90267f8de1093743d7695f,
flashed and verified but console unavailable. Restored original
spans, five components and runtime successfully. Offline comparison
found missing MTD rootfs node in plain kernel DT, likely cause;
no captured first-attempt boot trace to prove it.
Second attempt used known board-can-selftest.dtb SHA256
87c8fe870ac985f707aed9974f649d3486ceae12ae987bc597d84a8ce0126106
with only wifi-irq node added using known-wifi.dtso (external
intmtx phandle resolved by overlay). Decompile diff confirms
only added node, including level-high 120/122. Result 10996 bytes,
SHA256 badb233bc5f0bd009f120fc24d4c6a3f0e50117f2e6cb29c10fd9175fa7cb522.
Preserves MTD rootfs and previous board peripheral properties.
Private overlay source retained and reproduced in this BSP tree.

## Bench results

Verified original five flash components and exact erase spans
before programming. Candidate kernel/DTB verified. Linux 6.18 RV32
CramFS, both harts online, wifi-irq platform driver bound.
Physical readback: MAC 120 -> Linux virq 14 -> CLIC slot 20;
PWR 122 -> Linux virq 15 -> CLIC slot 21. Both banks masked.
Zero observed IRQ delivery on either CPU at every check.
Three sysfs unbind/bind cycles; IRQ actions absent while unbound;
same mappings and fresh successful physical readback on each bind.
Initial reservation + 3 rebinds, same boot, not 4 boots.
Marker S31_WIFI_IRQ_MASKED_BENCH_PASS; candidate command rc=0.
Kernel log screening zero matches. No radio clocks/PHY/RF, no vendor
execution, no group state machine wiring or actual IRQ delivery.
Unbind frees actions, does not demonstrate OF domain disposal,
slot reuse or failure quarantine under injected faults.

Rollback restored full original DTB and XIP erase spans (12288 and
4304896 bytes), verified both and all five original components.
First runtime check after rollback timed out, so session status 97
(RESTORE_FLASH_VERIFIED_RUNTIME_UNCONFIRMED); explicit RTS reset
with capture then confirmed original Linux both harts and eth0,
RESTORED_RUNTIME_PASS, status 0, kernel log screening zero matches.
No additional flash write in recovery; UART free. This is a reset,
not an independent physical power cycle.

Private evidence on Orion s31-wifi-reserve-20261128 and
s31-wifi-reserve-20261128-retry. Summary archive on both devices:
wifi-reserve-bench-01/evidence-summary.tar.gz, 23795 bytes SHA256
c0c99327c8115d67d0f6a07aac7ec063735745d5b72603278e244c165347c301.
Archive manifest verified after transfer. Raw UART retained on
Orion: candidate.uart 89420 bytes SHA256
10ae1a9f742d3053e4cff4136d64b511a5c22dd6ddd9f0df9f4191a2d7dc60b0;
restored-reset.uart 25722 bytes SHA256
aa23033f22d3d6b8c193a35a25add1acdea1f9073a0172274d8dafcd3574af87.
No raw logs, hardware identifiers or vendor code published.

Next: grouped dispatch and kernel-mediated resource proof,
including peripheral status/ACK and deassertion, PHY/clocks/DMA,
before enabling physical interrupts. No upstream PR yet.
