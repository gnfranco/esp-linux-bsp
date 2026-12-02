#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline S31 finite RX DMA capture inspection; never access live DMA."""
import argparse
import json
import struct
import zlib
from pathlib import Path

POOL_START = 0x2F030000
POOL_END = 0x2F070000
COUNT = 4
DESC_SIZE = 12
DESC_BYTES = COUNT * DESC_SIZE
BUF_SIZE = 2216
TOTAL = DESC_BYTES + COUNT * BUF_SIZE
MASK14 = (1 << 14) - 1


def decode_beacon(record, *, frame_offset, fcs):
    """Check one explicitly located MPDU; do not hunt for frame signatures."""
    if fcs not in ("present", "absent"):
        raise ValueError("explicit FCS policy required")
    if not 0 <= frame_offset < len(record):
        raise ValueError("frame offset outside descriptor length")
    frame = record[frame_offset:]
    if fcs == "present":
        if len(frame) < 40:
            raise ValueError("truncated beacon/FCS")
        expected, = struct.unpack_from("<I", frame, len(frame) - 4)
        frame = frame[:-4]
        if zlib.crc32(frame) != expected:
            raise ValueError("FCS mismatch")
    if len(frame) < 36:
        raise ValueError("truncated beacon")
    fc, = struct.unpack_from("<H", frame)
    # First-beacon profile: conventional, unprotected management MPDU.
    if fc & 0xff != 0x80 or fc & 0xc700:
        raise ValueError("not a conventional beacon")
    if frame[4:10] != b"\xff" * 6:
        raise ValueError("beacon destination not broadcast")
    for addr in (frame[10:16], frame[16:22]):
        if not any(addr) or addr[0] & 1:
            raise ValueError("invalid transmitter/BSSID")
    seq, = struct.unpack_from("<H", frame, 22)
    if seq & 0xf:
        raise ValueError("fragmented beacon")
    tsf, interval, capability = struct.unpack_from("<QHH", frame, 24)
    if not interval:
        raise ValueError("zero beacon interval")
    ssid = None
    channel = None
    cursor = 36
    while cursor < len(frame):
        if len(frame) - cursor < 2:
            raise ValueError("truncated information element header")
        tag, size = frame[cursor:cursor + 2]
        cursor += 2
        if size > len(frame) - cursor:
            raise ValueError("truncated information element body")
        value = frame[cursor:cursor + size]
        if tag == 0:
            if ssid is not None or size > 32:
                raise ValueError("invalid or duplicate SSID")
            ssid = value
        elif tag == 3:
            if channel is not None or size != 1 or not 1 <= value[0] <= 14:
                raise ValueError("invalid or duplicate DS channel")
            channel = value[0]
        cursor += size
    if ssid is None:
        raise ValueError("missing SSID element")
    return {
        "classification": "fcs-valid-candidate" if fcs == "present"
                          else "structural-candidate-no-fcs",
        "transmitter": frame[10:16].hex(":"),
        "bssid": frame[16:22].hex(":"),
        "ssid_hex": ssid.hex(),
        "ssid": ssid.decode("utf-8", errors="backslashreplace"),
        "channel_ds": channel,
        "tsf": tsf,
        "interval_tu": interval,
        "capability": capability,
        "sequence": seq >> 4,
        "mpdu_bytes": len(frame),
    }


def inspect_capture(first, second, *, base, frame_offset=None, fcs=None):
    """Inspect two already-quiesced snapshots of the same finite allocation.

    Equality is a consistency check, NOT evidence that DMA is stopped.
    Owner-clear and length interpretation are candidate hardware contracts;
    this function cannot establish hardware completion or RF reception.
    """
    if len(first) != TOTAL or len(second) != TOTAL:
        raise ValueError(f"capture must be exactly {TOTAL} bytes")
    if first != second:
        raise ValueError("capture snapshots differ")
    if base & 3 or not POOL_START <= base <= POOL_END - TOTAL:
        raise ValueError("allocation outside aligned identity SRAM pool")
    if (frame_offset is None) != (fcs is None):
        raise ValueError("frame offset and FCS policy must be supplied together")
    if frame_offset is not None and (frame_offset < 0 or fcs not in ("present", "absent")):
        raise ValueError("invalid frame layout")
    rows = []
    for index in range(COUNT):
        control, buffer, next_desc = struct.unpack_from("<III", first, index * DESC_SIZE)
        size = control & MASK14
        length = (control >> 14) & MASK14
        owner = control >> 31
        expected_buffer = base + DESC_BYTES + index * BUF_SIZE
        expected_next = base + (index + 1) * DESC_SIZE if index + 1 < COUNT else 0
        row = dict(index=index, control=f"0x{control:08x}", owner=owner,
                   flags_30_28=(control >> 28) & 7, size=size, length=length,
                   buffer=f"0x{buffer:08x}", next=f"0x{next_desc:08x}")
        rows.append(row)
        # Never follow addresses supplied by hardware; use fixed local offsets.
        if buffer != expected_buffer or next_desc != expected_next or size != BUF_SIZE:
            row["state"] = "invalid-geometry"
        elif length > size:
            row["state"] = "invalid-length"
        elif owner:
            row["state"] = "hardware-owned"
        elif not length:
            row["state"] = "empty-owner-clear"
        else:
            row["state"] = "owner-clear-candidate"
            if frame_offset is not None:
                start = DESC_BYTES + index * BUF_SIZE
                try:
                    row["beacon"] = decode_beacon(
                        first[start:start + length], frame_offset=frame_offset, fcs=fcs)
                except ValueError as exc:
                    row["frame_rejected"] = str(exc)
    return {"base": f"0x{base:08x}", "snapshot_bytes": TOTAL,
            "hardware_completion_proven": False, "rf_reception_proven": False,
            "descriptors": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    parser.add_argument("--base", required=True, type=lambda s: int(s, 0))
    parser.add_argument("--frame-offset", type=lambda s: int(s, 0))
    parser.add_argument("--fcs", choices=("present", "absent"))
    args = parser.parse_args()
    try:
        # Bound reads even when passed an unexpectedly large file.
        with args.first.open("rb") as f:
            first = f.read(TOTAL + 1)
        with args.second.open("rb") as f:
            second = f.read(TOTAL + 1)
        result = inspect_capture(first, second, base=args.base,
                                 frame_offset=args.frame_offset, fcs=args.fcs)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
