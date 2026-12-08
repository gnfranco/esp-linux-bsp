# D87-A — reference startup instruction witness safety gate

Date: 2026-12-08 UTC. Parent: [D86-D](wifi-trace-range-d86d.md).
Decision: **NO-GO physical reference capture until independent stop bound is established.**
No source patch, build, board access, modem MMIO, or native beacon.

## Witness and limits

Conditional Codex review rc=0 confirmed D86-D cold range selection and nominated S31 ROM byte-PC interval 2f827844–2f827848 (inclusive), filtered iaddr P>=/S<=/P&&S, notify off. The first instruction is the known D85 store old OR BIT(28) to 20109c18; the second is the next load. Exact anchored sync at 2f827844 within normal CPU0 IDF setup, before the first esp_wifi_set_promiscuous(true), is a positive execution witness. A later/absent hit is inconclusive. This is not an actual bus write/value capture, caller identification, ordering against 3800 or internal MAC RX, bit28 isolated 0->1 transition, safe native inverse or RF proof.

## Focused local deadline audit

Codex rc=0, SDK pinned 08e0d30a74ad0bfd5a34933142b80f45619ee410, D82 source and configuration checked:
* D82 main/Wi-Fi/sys_evt CPU0. Startup before PRE uses synchronous SDK calls and normal readbacks with no documented maximum-return-time contract. esp_wifi_init enters esp_wifi_init_internal without timeout; S31 adapter exposes indefinite queue/mutex/event waits. No single call both proven bounded and guaranteed to cover store.
* Existing 400 ms RX deadline starts later. Elapsed-time rejection, nonstall/nonloop static TCM containment and external UART reset recovery are not a firm local stop deadline for sparse captures.
* Pinned esp_timer dispatch task CPU0, level-1 CPU0 SYSTIMER interrupt, ISR dispatch disabled. Enabling ISR dispatch removes task scheduling dependency but cannot guarantee delivery during masked/higher-priority interrupts. RISC-V port raises interrupt threshold. No audited bound on masks in opaque calls.
* Interrupt watchdog 300 ms checks both cores' tick progress; a task can hang with ticks running. Task watchdog 5 s monitors idle tasks, no panic configured. Neither owns TRACE OFF or rollback. A future ISR stop would need explicit owner races, serialized arming/ON vs expiry, only one OFF winner, stop/disarm/quiescence before drain, exact readback and static containment on uncertainty; still no proof under masked interrupts.
* [S31 TRM v0.2](https://documentation.espressif.com/esp32-s31_technical_reference_manual_en.pdf) §1.8.4 documents software TRACE_TRIGGER_OFF and Debug Module trace-off action 3. Debug trigger match is not an independent time deadline. §1.8.1 describes optional hart-reset behavior resuming on reset deassertion; this is not qualified autonomous stop/restore. Pinned S31 SOC ETM source/register headers showed no named TRACE stop/task bridge; TRM search also no named TRACE ETM or TRACE_TASK. This is bounded negative source evidence, not exclusion of undocumented hardware.

## Decision / next evidence gate

Do not enable trace across opaque Wi-Fi setup yet, do not alter watchdog/timer/interrupt masks, reset, debug, ETM or RF configuration based on inference. A documented independently qualified deadline/stop path that remains effective during CPU0 masked interrupts is needed, or a genuinely discriminating shorter bounded reference call with verified target execution opportunity. The previously recorded D76 state 10003802 establishes bit28 high at that sample only. Repeating it will not prove transition, value/order or inverse. D85 native bit28 write remains NO-GO. Prior B/C/D physical traces and 34-file manifests intact. Kernel 49a9d9cbd178 unchanged; flash/runtime restored and UART free after D86-D. No upstream PR.
