# D83 synthetic gain-sequence model

`generate_gain_sequence` in [model.py](model.py) is a host-only Python reference model of the archived generator's integer mapping with diagnostics disabled. It returns an immutable tuple of synthetic packed integers and a terminal index. It has no hardware, ROM, driver, or calibration interface. Physical RF units, the RF transfer function, and equivalence to a native gain table remain unverified.

## Mapping

```text
segment widths + starts ──→ segment i and integer code c ──→ divmod(c, 6) = (q, r)
                                     │                                   │
                                     └──→ RF code[i]         lookup[q] ←──┘
                                               │                 │       r
                                               ▼                 ▼       ▼
packed entry at index k = (RF code[i] << 12) + ((lookup[q] << 4) & 0xffff) + r
                                               │
                                               ▼
                after append: c > stop_threshold → return k
                              otherwise         → increment c and continue
                                                  or return 85 at the bound
```

Start at segment zero with its start code. Before each entry, if the current segment is nonfinal and the code equals its start plus its width, advance to the next segment. Skip zero-width segments while another segment follows, then reset the code to the selected segment's start. An initial zero-width segment therefore advances immediately when another segment exists. The final segment always uses its start upon entry, even with width zero, and its width does not limit its run. A transition can reset the code in either direction. Packing uses addition, so overlap between the RF term and shifted lookup term can carry.

The generator writes at most **85 entries**, at zero-based indices **0–84**. The first entry whose code strictly exceeds the threshold is included, and its index is returned. A threshold stop at index 84 returns **84** with 85 entries. If all 85 entries satisfy the threshold, the return is the bound sentinel **85**, also with 85 entries. The entry count is therefore `len(result.entries)`. Only a threshold stop has a count of `terminal_index + 1`.

## Host input and output domain

| Parameter | Accepted domain |
| --- | --- |
| `segment_widths`, `segment_starts`, `rf_codes` | Equal-length arrays of 1–256 elements, indexed by segment |
| Segment width | 0–127, the nonnegative signed-byte range |
| Segment start and emitted integer code | 0–41, covering the seven lookup buckets with six codes each |
| RF code and encoding lookup element | Unsigned halfword, 0–65535 |
| `encoding_lookup` | Exactly seven caller-provided elements |
| `stop_threshold` | Unsigned 32-bit integer |
| `output_capacity` | 0–85, default 85 |

Scalar values require Python integers, excluding booleans. The model accepts caller-provided synthetic inputs only. It checks generated codes after segment transitions and before indexing the lookup. An out-of-range code or insufficient output capacity raises `ValueError` without returning partial results or modifying caller arrays. Negative widths are outside the model's declared domain. The 256-segment limit keeps segment indices within an unsigned byte.

## Hand-derived width perturbation

Use synthetic starts `(5, 4)`, RF codes `(1, 2)`, lookup `(3, 9, 14, 20, 25, 30, 37)`, and threshold 6. Codes 4 and 5 use quotient zero, with encoded contributions `0x34` and `0x35`. Codes 6 and 7 use quotient one, with contributions `0x90` and `0x91`. The two RF terms are `0x1000` and `0x2000`.

| Widths | Codes by segment | Packed sequence in hex | Terminal index |
| --- | --- | --- | --- |
| `(1, 1)` | 5 / 4, 5, 6, 7 | 1035, 2034, 2035, 2090, 2091 | 4 |
| `(2, 1)` | 5, 6 / 4, 5, 6, 7 | 1035, 1090, 2034, 2035, 2090, 2091 | 5 |

Increasing only the first width delays the segment transition by one entry. Code 6 is emitted with the first segment's RF term, and code 7 still triggers the stop in the second segment.

Run `python3 -B test_model.py -v`. The 11 test groups cover the hand-derived perturbation, min/max inputs, packing and all quotient boundaries, zero-width and ordinary transitions, last-slot precedence and the bound sentinel, and rejection of invalid input shapes, scalar ranges, generated codes, and insufficient output capacity.

## Evidence and native prerequisites

The existing D83 contract run recorded exit status 0. The local ROM ELF SHA-256 matched the Orion ECO0 archive manifest, and the 312-byte generator disassembly span matched the corresponding ELF bytes. The archived contract reports physical matches for three other ROM ranges, including the index consumer. Direct silicon identity of the generator itself remains unverified. Validation here used the existing read-only evidence and the synthetic host tests. [D83 report](../wifi-rx-gain-generator-contract-d83.md)

A native proposal still needs independently justified S31 provenance for the per-mode RF codes, segment widths and starts, encoding lookup, and threshold selection. It also needs provenance for the writer's per-mode RF-indexed coefficient pairs, BB DC base and correction values, IQ field, and mode/control inputs, including the calibration lifecycle that supplies and retains them. Exclusive gain-port ownership and lifecycle under the existing guards remain prerequisites for a native trial.
