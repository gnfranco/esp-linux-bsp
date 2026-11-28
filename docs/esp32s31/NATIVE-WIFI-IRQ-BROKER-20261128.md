# Native Wi-Fi IRQ broker: disabled reservation checkpoint (2026-11-28)

Kernel base 95d9d308df6e980d4b1a421c694be09b290c79a9.
Experimental kernel commit 4d15bbaac9ec2e9f24c04eae9410931ed46a3bdb,
branch experiment/s31-native-wifi-irq-broker in gnfranco/linux.
Codex GPT-6.2-Astra medium completed implementation (exit 0).
Supervisor independently reviewed and replayed the object and DTB builds.

New drivers/soc/esp32s31-wifi-irq.c validates exactly two named
level-high INTMTX resources MAC=120 and PWR=122, resolves them
through platform_get_irq_byname, rejects equal Linux IRQs, and
requests exclusive actions with IRQF_NO_AUTOEN|IRQF_TRIGGER_HIGH.
Devres releases/synchronizes installed actions on failure/unbind;
this is not proof of disposal of OF IRQ-domain mappings.
The handler returns IRQ_NONE; there is no dispatch, ACK, enable,
userspace interface, vendor callback, or RF/MMIO operation.
CONFIG_ESP32S31_WIFI_IRQ defaults off, and the common S31 DT node
is explicitly disabled. No changes to INTMTX or CLIC drivers.

IMPORTANT: IRQF_NO_AUTOEN suppresses Linux IRQ startup, not
necessarily physical CLIC masking before INTMTX route allocation.
Do not enable the DT node until this prerequisite is qualified.
Need inspect both harts, stale enable/pending and allocation/free
ordering in irqchip. Do not equate release of IRQ actions with
release of the domain mapping. No hardware probe executed.
No grouped dispatch state machine or KUnit tests yet.

Validation: Codex and supervisor independently replayed saved
Kbuild compiler flags using prepared F-only kernel headers,
with -Werror, for built-in and -DMODULE object variants. Both
RV32 ILP32 soft-float ELF objects compiled. Both board DTBs
compiled and decoded; names, sources, level-high and disabled
status checked. Checkpatch and git diff --check passed.
A fresh Kbuild attempt stopped at missing flex; no complete
kernel link or .ko link was performed. No firmware changes.

Private evidence:
~/deps/s31-research/wifi-first-20261127/codex-irq-broker-01/agent.log
~/deps/s31-research/wifi-first-20261127/irq-broker-kbuild-01.log
~/deps/s31-research/wifi-first-20261127/irq-broker-repro-01/compile.log
Marker S31_WIFI_IRQ_OBJECT_DTB_PASS.
Builtin object SHA256 f52c631acb04444c7ecbb1f0b6d059216e1f545f87e47b2100009219b666e5df.
Module-define object SHA256 6ec47caa4ae4ed1b89a1586ff1f3416191c3449bbff1a3588d8d6c8b40ac0878.
Compile log SHA256 1d5a6c80718b09b6ace95dc243ec365dfa2cc8cfb36b705fd795b35f53301871.

Next: qualify initial physical masking and mapping lifetime,
then implement/test group sequence, event coalescing, exclusive
dispatcher and fail-closed ACK contract offline. Maintain disabled
DT until safe. Restore full Kbuild prerequisites before hardware.
