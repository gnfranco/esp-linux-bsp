# S31 analog clock phase observation and PAU/REGDMA admission research

Continuation of NATIVE-WIFI-PREPARED-ANALOG-SNAPSHOT-20261129.md.
Kernel d78e0021acb3ea36325c5ebcd2c1dd19bf309e78.

## Scope and review

Codex CLI 0.172.0 gpt-6.2-astra medium, read-only review,
timeout300, exit0, elapsed 143.25s. Private codex-review.log.
IDLE analog aperture is not qualified: root enable and HP bus
gate do not prove endpoint reachability when modem state maps
and PLL consumer are restored. An MMIO read could stall beyond
a software timeout. Do not probe even DATE in this phase.
Existing explicit analog-snapshot opt-in now also observes fixed
HP, SYSCON, LPCON and PMU control words, double-read with the
journal baseline checks before and after. Additional LPCON
force-on and reset control reads are from the qualified window.
No added MMIO writes or analog master reads outside PREPARED.
Admin-only analog_clock_audit attribute in runtime, existing
owner lifetime and lock; removed with devres on clean detach.
It explicitly reports analog_mmio=not_qualified. No access grant.
Final incremental XIP/dtbs build, strict checkpatch 0/0/0,
existing three selftests with ASan/UBSan and analog sample
predicate 24/24 normal/sanitized PASS. Restricted config unchanged.

## Physical bench

XIP 4232908 bytes SHA256
051226aa946925ad9c069502e21bcf6cc01d87261caa91e7681dec660404df8c
DTB unchanged 11697 bytes SHA256
b2d66b8daf548a86a82f3e8ef7f58a383c3e763a92ea44e5b4da97c093e31e07
Delta from previous analog image SHA256
314bbbd89aab319684d81b5df35659b4c3291cf208bbd8e474005aa4d410b870.
First attempt boot demonstrated complete baseline/held/restored
observations and 69 SAR checks. UART completion marker was
interleaved with asynchronous USB messages; test harness timed
out on /dev/mem open refusal. Candidate rc1; restored both exact
spans, five original slots and runtime, UART free. Retest same
image after adding 6s boot settle to UART script.

Retest candidate rc0. Exact phase snapshots:

    baseline/restored:
    hp_ctrl=00000001 hp=00000025 sys=00201002 sys_map=00000000
    lp=00000004 lp_force=00000004 lp_map=00000000 lp_reset=00000000
    ana_power=40000000 state=91080002 pll_state=ffff0000

    held:
    hp_ctrl=00000001 hp=0000003d sys=10201002 sys_map=64646400
    lp=00000004 lp_force=00000004 lp_map=66660000 lp_reset=00000000
    ana_power=40000000 state=91580002 pll_state=ffff0000

Three independent runtime readings match restored baseline exactly
and report analog_mmio=not_qualified. S31_ANALOG_IDLE_CLOCK_REFUSAL_PASS.
Previous analog snapshot matched; 69 SAR checks, calls=0.
Restricted /dev/mem and debugfs tests, both harts, six MMIO claims,
two masked IRQ actions, LP runtime audit, suspend veto, clean unbind
and runtime rebind refusal PASS. No screened kernel faults.
Both original spans and five slots restored and verified, explicit
reset original runtime PASS, UART_FREE, FINAL_STATUS=0.
Private Orion s31-prepared-analog-idle-20261129 and
s31-prepared-analog-idle-retest-20261129; replicated summary and all
manifest entries verified at linvora-dev prepared-analog-idle-01.
Archive SHA256:
82dbe4a601cbcec7846857b482663712b7d388c228440937a3db359c20358028.

## PAU/REGDMA source audit

New wifi-pau-source-audit.py verifies 8 pinned Git blobs and SHA256
from local ESP-IDF 08e0d30a74ad0bfd5a34933142b80f45619ee410.
Executed on Orion, S31_PAU_SOURCE_AUDIT_PASS. The SDK retention
PHY sequence writes analog master root/CONF0/burst registers,
RF power and SAR/TSENS settings. Autonomous PAU is a real competing
agent, not a Linux mutex participant.
HP_SYS_CLKRST 0x20587000 +0x80 bits0/1 control REGDMA clock/reset.
SDK disable sequence clears clock enable and asserts reset; not
executed here. PAU 0x20341000; START/START_MAC and ETM START are
write-triggered, not idle status. LP_SYS 0x20700000 +0x15c contains
link head (default 0); +0x154/+0x158 configure backup and branch
parameters. SDK HAL writes link head there. No physical PAU state
measured and no access or disable authorized.
Next: first observe HP REGDMA gate/reset from already qualified
syscon, identify LP_SYS provider/claim and safe link-head access,
audit exact boot firmware and retention ownership. A zero link
head or momentary idle alone is not proof of durable exclusion.
Do not reset or gate an active shared PAU. Keep the write journal
boot-only until no-vendor runtime admission and checked release
contract exist. No vendor PHY or RF call in this experiment.
