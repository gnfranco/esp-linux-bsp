# D68-C reference experiment

See ../wifi-idf-rx-reference-d68c.md for physically qualified results and
hashes. This standalone ESP-IDF app is not a Linux driver or operational
firmware. Build only on the documented pinned S31 SDK.

## Build and validate

Set the isolated IDF environment for the pinned SDK and compiler; use
`idf.py -B <build-dir> -D IDF_TARGET=esp32s31 reconfigure` from reference-app,
then `ninja -C <build-dir> -j3`. Reuse the existing Linvora-dev SDK and
Python environment where available. Do not initialize unrelated submodules.
Run `python3 -B test-validate-reference.py`. The app uses a static register
vector, read-only guards and bounded metadata-only callback observations.

## Bench

The bench scripts are the physical procedure used with the W510 D68
qualification. Copy them into a private trial directory along with
validate-reference.py, the original flash backup and manifest, and the
previously qualified helpers directory (from D68). Copy only the generated
flasher_args.json and its three named binaries from the verified build.
Create PACKAGE-SHA256SUMS for these four files. Verify candidate/rollback
spans using prepare-spans.py before writing. Run observe-bench.sh; it
requires UART exclusivity, an independent managed link at 2442 MHz,
external beacons and zero capture drops. It calls bench.sh which verifies
the full original digest, writes the candidate, verifies the full image,
captures the UART result, and restores/verifies original flash and runtime
even if the functional validation fails. Keep raw logs private. Do not run
on another device or with a different baseline or flash layout without
requalification. The monitor is a witness of channel-7 beacon traffic,
not a measurement of absent RF emissions.

Run `python3 -B validate-reference.py <reference.uart>` and
`python3 -B compare-v1.py <reference.uart>` in the d68-c source directory.
