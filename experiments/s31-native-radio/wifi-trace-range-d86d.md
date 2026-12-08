# D86-D — cold TRACE0 range comparator physical discriminator

Date: 2026-12-08 UTC. Parent: [D86-C](wifi-trace-unfiltered-d86c.md).
Decision: **partial range-start witness supported; strict full stream FAIL.**
No modem operation, no native kernel change, no native beacon.

## Source contract and QA

Identical D86-C direct ON, fence, four 32-bit NOPs, OFF, fence/return. Same linked PCs and guarded static TCM arena, CPU0 POWERON, PMS, root 0 -> 3 -> 0, TRACE1 read-only, full address/nonloop/nonstall/no-restart, no competing trace or Wi-Fi/PHY definitions. Pinned SDK 08e0d30a74ad0bfd5a34933142b80f45619ee410. New documented comparator only: primary `iaddr >= first`, secondary `iaddr <= last`, P && S mode, notifications off. Comparator control 0x00010c14, filter 0x03. The range excludes the first D86-C captured PC, ON/OFF, and first NOP; includes the last three NOPs. Configure operands and comparator with filter disabled; set MATCH_COMP then FILTER_EN. Disable filter before restoring operands/comparator and other changed fields; verify exact readbacks before root closure.
* Codex implementation rc=0, incremental IDF build rc=0; 9/9 D86-D synthetic test groups independently rerun; 12 B/C groups passed by Codex. Original D68 source restored. No changes to B/C sources or evidence.
* ELF SHA-256 `3f96872014a10fa7e5f5ec729823eebe3ce0c6148455da013df09c4957f13e06`; app 174192 bytes SHA-256 `49afdd7d5a3cf93061aae908b3a6701721d9a31182f2988ab30a8af735aaa7c3`; bootloader, partition and args unchanged.
* Arena 2f00e880 size 0x120, ON 4000a1e0, begin 4000a1e4, first=4000a1ec, last=4000a1f4, end/OFF=4000a1f8. Assembly confirmed same instruction sequence and locations as D86-C.
* Delta 3477 bytes from D86-C SHA-256 `cfa9296535d879386254254db1a161ef3d8a6a4dec686465cc82b2449483469c`; package 7985 bytes SHA-256 `e19a7add2a107b891f714019767a7d489bb8bc9439f19dac737887d1015ac23b`; full candidate SHA-256 `4c87dedac0aa91f51447776254fb6f3d03513b8e64d6c428d310ed611e01813f`; independent delta replay and span manifests PASS.

## Physical evidence

W510 2442 MHz independent monitor, 700 external beacons captured, zero kernel drops (701 received by filter). Not a Wi-Fi RX/TX-silence qualification. UART rc=0 and ten exact markers. Both encoders PRE/POST reset defaults, root 0 -> 3 -> 0, guard/tail valid. ARMED start=2f00e890, end=2f00e950, full address config=0x10, filter=3, compare=00010c14, primary=4000a1ec, secondary=4000a1f4. STOP cursor=2f00e8c0 (+48), all other readbacks identical, FIFO=1, raw=0. Independent marker validation succeeded.

Strict parser remained unchanged and failed at offset 0: invalid packet length or anchor, rc=1. The separate inspector uses [S31 TRM v0.2](https://documentation.espressif.com/esp32-s31_technical_reference_manual_en.pdf) §1.5.5 boundary guarantee and §1.6.3.1 sync encoding, not arbitrary scanning. Independent replay: initial 14 zeros, contiguous index-0 full-address neutral support at offset14, index-1 format3/0 sync at offset19 with exact PC 4000a1ec. `D86D PARTIAL RANGE_START_SUPPORTED`. The 21-byte suffix is opaque to the inspector. No complete stream qualification, absence inference, or packet-loss guarantee beyond the observed guards/prefix.

Direct differential with identical linked PCs: D86-C filter=0 emitted sync PC 4000a1e4; D86-D comparator range emitted exact first allowed PC 4000a1ec, excluding the prior sync. **Evidence of range filtering on cold TRACE0, not general EQ, live RF trace, or MMIO data transport.** D86-B equality single-instruction hit remained unsupported.

## Restoration and evidence

Baseline, candidate, post-candidate, span-restored complete flash digest PASS. Original 16MiB SHA-256 `552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494`. Original Linux/runtime PASS, zero screened kernel-log matches; UART free, monitor returned to managed channel 7. FINAL_STATUS=1 solely strict parser rejection. No unrelated functional MMC or external storage claim.
34/34 manifest verified W510 and Linvora-dev. Private archive SHA-256 `356cb0b7932548515a5c36a2c079bd22ffd9bc23c0e9972d62d2feef846c11b7`. W510 `$Q/d86d-range`; Linvora `$R/d86-trace-contract/range/evidence`, `d86d-physical.private.tar.gz`, `anchor-replay.log`. [Source and validators](d86/range/). No private RF identifiers, raw trace, proprietary ELF or raw disassembly published.

## Next source gate: D87

Conditional Codex review rc=0 identifies positive-only target inclusive ROM iaddr 2f827844–2f827848. Lower PC is known store of old | BIT(28) to 20109c18 (D85), upper next load. A sync at lower PC before first normal esp_wifi_set_promiscuous(true) would directly witness execution within CPU0 startup; no bus completion, actual value, original zero-to-one transition, caller, internal MAC ordering, persistence, isolated native inverse or RF effect is proven. No hit remains inconclusive. Pinned reference main and Wi-Fi tasks are CPU0; must preserve normal IDF order and stop before passive RX. Need firm bound even when an SDK call hangs, clock/ownership, buffer, fault/stop and rollback gates. Targeted deadline audit initiated; no D87 source or physical candidate yet. No upstream PR; Linux 49a9d9cbd178 unchanged.
