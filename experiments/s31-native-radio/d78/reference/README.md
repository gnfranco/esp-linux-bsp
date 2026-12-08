# D78-A — one S31 BRX_ERR observation in the receiving reference

Pinned S31 ESP-IDF 08e0d30a74ad0bfd5a34933142b80f45619ee410.
D74 raw-first source, substituting only the isolated statistic address,
sampler name and log tags. BRX_ERR at 0x20104314[9:0] is the strongest
observed nonzero error statistic in the earlier two SDK getter trial.
This experiment adds one aligned read, before any explicit application
getter, after accepted beacon 1; immediate official SDK getter under
the same full clock/reset/RF guards. Original 400 ms passive window,
20 ms margin and 1 ms operation/adjacency limits. Require nonzero
non-ceiling raw low10 == SDK brx and at least one later accepted beacon.
No raw counter read on guard refusal, no retry/clear/config write,
association or active scan; official SDK calibration may emit RF.

Stage reference.c and d68_vector.def in the existing D68-C reference
app; build incrementally on Linvora-dev. Restore original source.
Use D74 first reference qualified physical scripts with complete
candidate/original digests, independent 2442 MHz monitor, rollback,
original runtime and UART/monitor cleanup.

```sh
python3 -B test-validate-d78brx.py
python3 -B validate-d78brx.py /path/to/private/reference.uart
```

This qualifies an empirical S31 error-statistic observation only,
not preamble, frame or RFPLL lock. A zero value is inconclusive.
Raw UART, network details, proprietary binaries and disassembly private.
See [D78 report](../../wifi-rx-brx-error-d78.md).
