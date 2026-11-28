# Native Wi-Fi IRQ and spinlock contract (2026-11-28)

Continuation of NATIVE-WIFI-TASK-LIFECYCLE-20261128.md and
NATIVE-WIFI-OSI-TARGET-20261128.md. Exact runtime ELF SHA-256
1a3a30b511390c1618dbff01cb147ac8e9fc11185230665e7c49240836658fac.
Kernel checkout 95d9d308df6e980d4b1a421c694be09b290c79a9.
GPT-6.2-Astra medium, read-only narrow audit completed status 0;
private evidence codex-irq-contract-01/agent.log. Supervisor
independently verified instructions, source blobs and hardware enum.
This is not code review of an implemented broker.

## Concrete source and interrupt identity

Pinned ESP-IDF commit fff9895c82d744c7237be8847347bdd1b07c6643.
Retrieved interrupts.h and interrupts.c from official public source;
Git blobs c0ac0a32cb05e9bd0e4b34fdfc3dd3d279f44a90 and
f7270cb3d2f10012fc931c5e2088b5fff98c778b respectively verified.
Private irq-pinned-sources-01 directory, no vendor binaries in Git.
Cross-compiled assertions against the actual enum confirm:
MAC=120, MAC_NMI=121, PWR=122, BB=123, COEX=128, count=169.
Only MAC/PWR are directly established by the first Wi-Fi registration
path. Do not enable NMI, BB or coexistence based on names alone.

ic_set_interrupt_handler: hal_init at c; _set_intr(cpu,122,1,1)
at 2c and _set_intr(cpu,120,1,1) at 3e, with CPU read from
g_wifi_menuconfig+52. _set_isr(1,wDev_ProcessFiq,NULL) at 52;
_ints_on(mask=2) tail call at 64. Both physical sources share
IDF logical IRQ 1. wifi_hw_start calls ic_set_interrupt_handler
at ea, then chip_enable at f2. Teardown:
_ints_off(2) at 12, _set_isr(1,NULL,NULL) at 20,
_clear_intr(120,1) at 2e, _clear_intr(122,1) at 3c,
hal_deinit at 44. wifi_hw_stop calls ic_mac_deinit at 102 before
ic_clear_interrupt_handler at 10a. The IDF clear_intr wrapper
has an empty body; Linux teardown cannot inherit that omission.
All addresses function-relative relocation or instruction offsets.

wDev_ProcessFiq is in .iram1.48. It calls MAC/PWR event getters
at 44/4e/58/62; MAC clears at 7c/84, PWR clears at a8/b2; then
can call pp_post at 142, lmacProcessRxSucData at 14c and
lmacPostTxComplete at 15a. These are actual direct callsites,
not proof of full ISR reachability, acknowledgement/deassertion
or safe latency. A userspace handler is not a hard IRQ handler.

## Linux ownership

irq-esp-intmtx.c owns per-source route registers in two windows,
allocates distinct CLIC slots 16..47, maintains src_to_slot under
raw_spin_lock_irqsave, rejects an already allocated source,
supports affinity movement and domain cleanup.
irq-esp-clic.c owns the enable, type and priority registers;
only level-high accepted, Linux sets its own priority policy.
DTS defines both controllers and hierarchy, no radio IRQ node.
No raw ROM routing or CLIC writes in userspace.
The Linux cap 127 covers both directly evidenced Wi-Fi sources
but excludes COEX 128. Hardware enum has 169 entries; do not
blindly enlarge the cap or clear additional routes without
register and privilege ownership verification.

## Spinlock and teardown

Pinned esp_coex_adapter.c blob ec8eddb75cdb0ef645fbb456e1ad8dec1a7b1555:
internal 8-bit-capable portMUX allocation, critical enter/exit
selected by ISR context, disable returns zero, restore ignores tmp.
wifi_init_in_caller_task loads g_intr_lock_mux at 8, calls
_spin_lock_create at 52 and stores at 54 before task creation at 8c.
ppTask calls _wifi_int_disable at 80 and _wifi_int_restore at a0
with the same handle. wifi_deinit_in_caller_task deletes it at 32
and clears at 34. Other references occur in RX and pp_post paths.
Do not replace an IRQ critical section by a plain pthread mutex
and claim equivalence. Kernel raw spinlocks/irqsave cannot be held
across a return to userspace. If execution stays in a trusted
userspace runtime, its critical-section contract must serialize
worker and deferred dispatcher, with Linux-owned IRQ masking and
explicit level acknowledgement, not global hart IRQ disabling.

## Next implementation contract (not yet implemented)

- Dedicated platform resource declaration for exactly MAC/PWR,
  use Linux domain/platform IRQ resolution rather than IDF slots.
- Map two dynamically allocated Linux IRQs to logical group 1.
  Validate configuration and affinity, install handlers masked.
- Group-level single dispatcher; mask/coalesce both sources,
  use a bounded sequence/generation protocol and exclusive owner.
  No unqualified vendor handler invocation in a hard IRQ.
- Prove peripheral status/acknowledgement and re-enable ordering,
  including events arriving while masked, lost-wakeup prevention,
  latency, ISR-derived queue semantics and shared-lock rules.
- Disable, synchronize, drain, verify device quiescence, then free
  resources; failure leaves the group masked. Do not hold kernel
  raw locks across userspace; no arbitrary MMIO or raw IRQ ioctl.
- Clarify shutdown ordering because original MAC deinit precedes
  IRQ clear; verify DMA and PHY quiescence independently.

Offline checker:
```sh
d="$HOME/deps/s31-research/wifi-first-20261127"
python3 experiments/s31-native-radio/wifi-irq-contract-audit.py \
 "$d/codex-runtime-next-01/repro-01/runtime.o" \
 "$HOME/deps/s31-research/radio-demand-20261127" \
 "$d/irq-pinned-sources-01" "$HOME/projects/linux-s31" \
 "$HOME/toolchains/s31-linux-kernel-gcc-14.1.1/bin/riscv64-esp-linux-musl-"
```
Marker S31_WIFI_IRQ_CONTRACT_STATIC_PASS, execution_allowed=false.
Private result irq-contract-audit-01.log SHA-256
bffb2831a7275e0afdad095b7cd9bb14fbc54c51fe4867e755920a94a865dc9b.
No IRQ registration, kernel patch, vendor execution, or hardware write.
