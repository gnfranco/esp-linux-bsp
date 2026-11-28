# Native Wi-Fi OSI logging callbacks (2026-11-28)

Continuation of NATIVE-WIFI-OSI-TARGET-20261128.md. Add two real
thread-context callbacks: _log_write and _log_writev. Existing
_log_timestamp is preserved. Pinned esp_adapter.c blob
48b2ba9dc31037f74b22917664423321a16af8d2; wrappers at 417-428.
Pinned runtime wifi_log uses offsets 332/336/340 (write/writev/time)
and already emits a separate prefix, body, and suffix. The prototype
forwards formats verbatim to stderr, serializes each call with stdio
locking and flushes; no extra prefix or IDF tag-level filtering.
Level and tag are deliberately unused for diagnostic output.
No claim of atomicity across the vendor's three calls. Null format
and output error fail-stop; no ISR/signal safety. The caller must
disable cancellation. Format/pointer validity and bounded runtime
are still the responsibility of trusted vendor code.

Normal and ASan/UBSan leak-enabled host tests passed: direct and
va_list formatting (including floating point and 64-bit arguments),
200 complete records from two concurrent threads, invalid format,
and /dev/full output failure. Integrated worker calls logging and
the existing services; normal and sanitized tests passed.
45/126 OSI v9 callbacks wired, 81 null, table unpublished.
Seven RV32 ILP32F static test ELFs built and ISA checked. No target
run of this revision, no vendor execution or flash write.

Reproduce with:
```sh
d="$HOME/deps/s31-research/wifi-first-20261127"
experiments/s31-native-radio/resources/build-radio-osi-services.sh \
 "$HOME/deps/s31-research/radio-demand-20261127" \
 "$HOME/toolchains/s31-linux-kernel-gcc-14.1.1/bin/riscv64-esp-linux-musl-" \
 "$d/osi-services-repro-new"
```
Private evidence osi-services-repro-06 and osi-services-repro-06.log;
marker S31_WIFI_OSI_SERVICES_REPRO_PASS.
Manifest SHA-256 a5612e2f83338875609a56b542a4d21e5bdf9d31f0f2081a0a73c6b65cbbc07d.
Integrated RV32 SHA-256 67ecb1ce18263e1a467793c2a216e9609cee55a50e43ea4ca73c68ce13ee1ac2.
Logging RV32 SHA-256 c4d3d889920b289ace538657e46f014c07508b726f20c0e22d2b210b99b43ae6.
Inventory SHA-256 a58760e90317f9cff81b23d5747972697538516bbf08dadc9e7f1930bf2356c4.
