# D82-C passive S31 ESP-IDF experiment

Experimental receiving reference only, not a Linux operational solution.
Pinned ESP-IDF 08e0d30a74ad0bfd5a34933142b80f45619ee410, same D68-C
reference-app build configuration. This source replaces only that
app's main/reference.c; d68_vector.def and base validators unchanged
from D78. Keep the 400ms window, no active scan, association or TX.
See [report](../../wifi-rx-gain-lifecycle-reference-d82.md).

Run the focused parser tests on Linvora-dev:

    python3 -B test-validate-d82gain.py

Replay all three validators on the same captured UART log:

    python3 -B validate-reference.py CAPTURE
    python3 -B validate-idf-route.py CAPTURE
    python3 -B validate-d82gain.py CAPTURE

The paired RAM sample is a software-lifecycle witness, not fresh
calibration, an atomic snapshot, actual gain RAM content, RX causality
or RFPLL lock. Do not copy reference values to native settings.
