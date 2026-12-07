# D75-A — receiving reference, read-only WIFI_BB_CFG

Use only the pinned ESP-IDF S31 SDK `08e0d30a74ad0bfd5a34933142b80f45619ee410`
and the previously qualified D68-C/D74-A reference configuration.
The source is derived from D74 raw-first but removes all explicit statistics
getter/MPDU reads. The only added peripheral observation is one matched
read pair at `MODEM_SYSCON_WIFI_BB_CFG_REG` (0x20109c18), after the first
accepted passive channel-7 beacon, before the next accepted beacon, with
existing live RF/clock/reset guards and 400 ms window.

Stage `reference.c` and `d68_vector.def` with the qualified
`d68-c/reference-app` build configuration; do not edit the installed SDK.
Build incrementally on Linvora, then use the D74 bench procedure with
complete candidate/original verification, independent RF monitor,
rollback and original runtime confirmation. No association, active scan,
probe request or deliberate TX. The SDK's official startup/calibration
may emit RF; the experiment does not claim TX-absence.

For offline validation on Linvora:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B test-validate-d75.py
python3 -B validate-d75.py /path/to/private/reference.uart
```

A strict qualified result can report BIT1=SET or BIT1=CLEAR. A mismatch,
missing later beacon, guard/deadline failure or malformed/duplicate
record rejects the capture. Do not equate reference PASS with native Wi-Fi
or RFPLL lock. Raw UART, network metadata, ROM bytes and binaries are
kept private. See [D75 report](../../wifi-rx-default-mode-d75.md).
