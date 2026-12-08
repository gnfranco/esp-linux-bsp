# D86-B — dedicated cold-boot TRACE0 physical qualification

Date: 2026-12-08 UTC. Parent: [D86-A](wifi-trace-observability-d86.md).
Decision: **hardware capture/rollback PASS; instruction-PC semantic qualification FAIL.**
No modem operation, no native kernel change, no native beacon.

## Contract and QA

Pinned ESP32-S31 SDK 08e0d30a74ad0bfd5a34933142b80f45619ee410, official S31 TRM v0.2 ch1. Dedicated alternative main, CPU0, POWERON only, no linked Wi-Fi, PHY calibration or SDK TRACE driver definitions. Focused Codex cold-ownership review rc=0 after a first refusal and focused resume; no arbitrary live ownership. PMS guards, root 0 -> 3 -> 0, both local gates already on, both encoder snapshots exact reset state. TRACE0 only, nonstall/nonloop, full addresses, primary iaddr equality, no IRQ, no debug trigger, no auto restart, no resync. Static aligned TCM arena 288 bytes, capture extent 192, 64-byte owned tail plus canaries. The separate benign entry functions each execute a 32-bit no-op and return; decoy followed by match exactly once. Bounded stop/drain, stable snapshot, exact cursor and configuration restoration before root closure. Source/strict host parser in [d86/cold](d86/cold/).

* Incremental pinned IDF build rc=0 (Linvora-dev); 4/4 synthetic parser test groups independently rerun.
* Linked arena 2f00e880 size 0x120, match 4000a1e0, decoy 4000a1e8; actual direct call and symbol agreement confirmed. Original D68 app source restored.
* ELF SHA-256 `16f7a1b90d2d3814b1e01cc5b346dd2d34a7a91366d4214d953ea400b3138c05`; app bin 174080 bytes SHA-256 `b6849a54899a383f606dcef29f03c60105f2921e9071f0e5df35ecdecc0c7c63`. Bootloader, partition table and flasher args unchanged from D82.
* D82 app delta checked by bspatch plus independent replay. Package SHA-256 `a9b4b4560b0ce755c2070ff2358fbdbc81fd04c302cebdd4f12edbf63fae71eb`; full candidate SHA-256 `b2c8ed16aec53e1ac71eadbe67a96b9d2be4bb16aaa8b28a5c1a2d6e61112a2e`.

## Physical observation and result

W510, independent 2442 MHz monitor; 820 external beacons captured, zero kernel monitor drops (821 received by filter). Not a Wi-Fi RX or RF-silence qualification. UART capture rc=0; ROM reset reason 1. All ten target markers produced. PRE/POST and T1PRE/T1POST identical exact reset state; both local gates 1, root 0 -> 3 -> 0. Armed start 2f00e890, end 2f00e950, cursor=start, config=10, filter=3, compare=0, primary=4000a1e0. STOP cursor 2f00e8b0 (+32), FIFO=1 (empty and idle), raw=0, canaries/tail valid. A5-prefilled buffer therefore changed via capture transport. Strict parser failed at offset zero: `D86B FAIL invalid packet length or anchor`. No matched PC decoded; no negative inference about PHY or equality filtering. Independent unmodified parser replay on Linvora-dev rc=1.

The directed post-capture Codex audit rc=0 confirmed the linked entries and exact S31 filter setup. Initial 14 zero bytes are anchor-width, but the audited manual does not establish an anchor at capture start. Following five bytes fit a format-3/subformat-3 support record, index 0, full address, tracing disabled, qualifier nochange, no PC. Remaining 13 zeros lack a documented S31 stop padding contract. Other-target IDF tests skip zero runs; that is not S31 evidence. Do not relax the parser. No proof of loss, match, absence, or packet framing. Next single discriminator: dedicated bounded nonstall/nonloop unfiltered assembly window (FILTER_EN=0 documented always match), exact linked PC and strict decoding; if no valid sync, no instruction transport qualification. No modem writes or live trace.

## Restoration / evidence

Baseline full digest, candidate full digest, candidate post-run digest, modified span restore and full 16MiB digest all PASS. Original flash SHA-256 `552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494`. Restored kernel boot/runtime PASS, no screened kernel-log matches, eth0 present, CPUs 0-1, UART free. Managed monitor restored channel 7. FINAL_STATUS=1 solely strict parser rejection. No MMC/USB external storage or other unrelated requalification claim.

34/34 manifest files verified on W510 and Linvora-dev. Private evidence archive SHA-256 `aa2c1892e26fe6ec63ca7bcdf94180291ee27d84d37f32cad6203f83f61f97ba`. W510: `$Q/d86-trace-qualify`; Linvora-dev: `$R/d86-trace-contract/evidence` and `d86-physical.private.tar.gz`; original backup and evidence intact. No home network identifiers, proprietary libraries, ELF, raw disassembly or raw physical capture published. Kernel experimental branch 49a9d9cbd178 unchanged; no upstream PR.
