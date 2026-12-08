# D86-C — cold TRACE0 unfiltered instruction-PC transport

Date: 2026-12-08 UTC. Parent: [D86-B](wifi-trace-cold-qualification-d86.md).
Decision: **unfiltered instruction-PC delivery demonstrated; strict complete capture FAIL; filter and radio use not qualified.**
No modem operation, no native kernel change and no native beacon.

## One discriminator / QA

Same dedicated cold-only ESP-IDF app contract as D86-B, pinned SDK 08e0d30a74ad0bfd5a34933142b80f45619ee410. Pinned S31 header defines FILTER_EN=0 as always match. All filter and comparator registers retained reset values, nonstall/nonloop/full-address/no-restart capture. CPU0 POWERON, PMS and root gates, TRACE1 read-only, static guarded TCM arena 288 bytes, 192-byte extent. Direct assembly ON store, fence and four 32-bit no-ops, OFF store, fence/return. No calls between ON/OFF; interrupt preemption possible but nonloop contains writes. No RF/PHY/Wi-Fi or competing SDK TRACE definitions linked. Bounded drain; exact readback and rollback. The original D68 source was restored after incremental build.
* Codex implementation rc=0; incremental IDF build rc=0; eight host test groups PASS (four strict, four separate anchor inspector). D86-B source/parser unchanged.
* ELF SHA-256 `181ede72ffcc08f08c448b33f349554d3dc9e23092b375a46f98f9c3da81e0ed`, app bin 174016 bytes SHA-256 `1bcd8837e1950969969bc8d42f14abf4cc45e399885e89e115bd685071c24295`. Remaining boot images/args unchanged from D86-B.
* Arena 2f00e880 size 0x120; ON 4000a1e0, begin 4000a1e4, end/OFF 4000a1f8. Linked instructions confirmed, no proprietary raw disassembly published.
* App delta 3138 bytes against D86-B, SHA-256 `10683a077c36e5e29ccdf4ce128e09f1e8f96742f35b6270d6343dff5859fe65`. Package 7406 bytes SHA-256 `c121f1775faffec67f5978ad58e9a1add85041b18b99e5c7fc46304bbed0aa9a`; full candidate SHA-256 `92833c0aacfeadb04a49152ec6d574174490da67eba069dfca048b98874960f9`, independent delta replay and both span manifests PASS.

## Physical result and interpretation

W510 channel 7, 2442 MHz independent monitor, 820 external beacons, zero kernel drops (821 received by filter). This is not a Wi-Fi RX, TX-silence or functional qualification. UART rc=0 and all ten D86C markers. Cold root 0 -> 3 -> 0. Exact PRE/POST and T1PRE/T1POST defaults, local gates 1. ARMED start 2f00e890, end 2f00e950, config=10, filter=0, compare=0, both match registers=0. STOP cursor 2f00e8c0 (+48), FIFO empty/idle=1, raw=0, canaries/tail valid. All snapshot/length guards independently replayed.

Strict host parser unchanged rejected at offset zero, `D86C FAIL invalid packet length or anchor`, rc=1. Separate anchor inspector reuses all strict hardware marker guards but stops without claiming whole-capture PASS. Official [S31 TRM v0.2](https://documentation.espressif.com/esp32-s31_technical_reference_manual_en.pdf) §1.5.5 p43 establishes the first nonzero byte after at least 14 zeros as a packet boundary; §1.6.1-3 defines length/index and packet fields. This guarantees the boundary in the actual capture, not initial-anchor cadence or final padding.

| Offset | Index | Interpretation |
|---:|---:|---|
| 14 | 0 | Length 5 support, enable=0, qual=0, full addressing |
| 19 | 1 | Length 8 format 3/0 sync, full reconstructed PC 4000a1e4, branch=1, privilege=3, exact first instruction after ON |
| 27 | 2 | Length 8 format 2; possible OFF address if halfword full-address interpretation holds, not qualified |
| 35 | 3 | Length 5 support, enable=1, qual=1, full addressing |
| 40 | — | Eight zero bytes, undocumented stop-padding semantics |

Post-capture Codex audit rc=0: confirms exact sync, no trace-loss qualifier in the two identified support records, but unresolved format 2, enable ordering and trailing fill. The actual B capture has the same initial boundary and index-0 support but no demonstrated PC. **Delivered exact instruction address in the unfiltered case, not a qualified complete decoder or filtered trace.** Do not shift comparator operands just because sync encodes halfword addresses. S31 header documents P/S iaddr range; next discriminator is a short range-filtered capture using linked byte addresses, with a range excluding the previously observed first instruction, no modem writes; require an anchored sync in the range and distinguish complete stream qualification from partial PC evidence.

## Restoration / evidence

All baseline/candidate/post-candidate and restored full 16 MiB flash digests PASS; original SHA-256 `552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494`. Original Linux/runtime PASS, zero screened kernel-log matches, UART free, monitor returned to managed channel 7. FINAL_STATUS=1 solely strict parser rejection. No unrelated MMC or storage qualification.
34/34 manifest files verified W510 and Linvora-dev. Private archive SHA-256 `68ab495138630646b7cbcf7bdc4ad44b86dbbfdd57ff47e3e24d0dc84ac480f4`. W510 `$Q/d86c-unfiltered`; Linvora-dev `$R/d86-trace-contract/unfiltered/evidence`, `d86c-physical.private.tar.gz`, `anchor-replay.log`. [Public source and tests](d86/unfiltered/). No network identifiers, raw physical stream, proprietary libraries or ELF published. Linux 49a9d9cbd178 unchanged; no upstream PR.
