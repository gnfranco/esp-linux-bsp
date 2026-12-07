# D76 — reference pre-promiscuous WIFI_BB_CFG observation

Pinned SDK 08e0d30a74ad0bfd5a34933142b80f45619ee410, S31.
Derived from D75-A; only two additional aligned reads of the same
S31 BB_CFG word, in one pair immediately before esp_wifi_set_promiscuous(true)
after channel setup, with the existing RF-live/CLK1/reset guard before
and after. Guard refusal must skip both reads. The original live
beacon-bracketed observation and 400 ms passive RX window are unchanged.
No new MMIO writes or deliberate TX; no association, scan or probe request.
Official SDK calibration may emit RF.

Stage reference.c and d68_vector.def in the existing qualified D68-C
reference-app, build incrementally on Linvora and restore the original
source. Use prior D75 reference bench scripts, with full original and
candidate digests, independent 2442 MHz monitor, restored runtime and
UART/monitor cleanup. Do not substitute the SDK for native operation.

```sh
python3 -B test-validate-d75.py
python3 -B test-validate-d76.py
python3 -B validate-d76.py /path/to/private/reference.uart
```

D76 requires the pre-pair and live pair stable and guarded, timeline
valid, and two accepted beacons strictly bracketing live pair.
Guard refusal may be reported as inconclusive only when the D75 live
baseline passes; missing second beacon rejects the capture. Do not
relax thresholds or infer causal meaning from residual fields 0x10003800.
See [experiment report](../../wifi-rx-lifecycle-pre-promisc-d76.md).
