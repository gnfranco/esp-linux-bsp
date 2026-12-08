#!/usr/bin/env python3
"""Read-only partial packet inspection, not a replacement for strict validation.

S31 TRM v0.2 sections 1.5.5 and 1.6.1-1.6.3.1. At least 14 zero
bytes establish the next nonzero byte as a packet boundary, not proof
of a complete capture. The initial cadence and final padding remain
unqualified. Never search for PC byte patterns or skip unknown bytes.
"""
import argparse
from pathlib import Path
from unittest.mock import patch
import validate_trace as strict

def inspect(data, begin, end):
    offset = len(data) - len(data.lstrip(b'\x00'))
    if not 14 <= offset < len(data):
        return ['NO_INITIAL_ANCHOR_BOUNDARY']
    lines = [f'ANCHOR_BOUNDARY prefix={offset}']
    index = 0
    while offset < len(data):
        remain = data[offset:]
        if not remain.strip(b'\x00'):
            lines.append(f'UNDECODED_ZERO_TAIL n={len(remain)}')
            break
        length = remain[0]
        if not 4 <= length <= 13 or length > len(remain):
            lines.append(f'UNDECODED_FRAMING offset={offset}')
            break
        got = int.from_bytes(remain[1:3], 'little')
        if got != index:
            lines.append(f'UNDECODED_INDEX offset={offset} index={got} expected={index}')
            break
        payload = int.from_bytes(remain[3:length], 'little')
        if length == 8 and payload & 15 == 3 and not payload >> 38:
            pc = ((payload >> 7) & 0x7fffffff) << 1
            branch = (payload >> 4) & 1
            priv = (payload >> 5) & 3
            inside = begin <= pc < end and not pc & 3
            lines.append(f'SYNC offset={offset} index={got} pc={pc:08x} branch={branch} privilege={priv} linked_window={int(inside)}')
        elif length == 5 and payload & 15 == 15 and not payload & ~0x04df and payload & 0x0400:
            qual = (payload >> 6) & 3
            lines.append(f'SUPPORT offset={offset} index={got} enable={(payload >> 4) & 1} qual={qual} full=1')
            if qual == 2:
                lines.append('TRACE_LOSS')
                break
        else:
            lines.append(f'UNDECODED_PACKET offset={offset} index={got} length={length} format={payload & 3}')
            break
        offset += length
        index += 1
    return lines

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('log', type=Path)
    for key in ('on','off','begin','end'):
        p.add_argument('--'+key, required=True, type=lambda s:int(s,16))
    a=p.parse_args()
    # Reuse the exact marker/snapshot/length validation; bypass only the
    # final strict decoder call, which remains unchanged and separately run.
    with patch.object(strict, 'decode', side_effect=lambda b,*args:b):
        data=strict.validate(a.log.read_text(encoding='ascii'),a.on,a.off,a.begin,a.end)
    for line in inspect(data,a.begin,a.end):
        print(line)
    print('PARTIAL_PACKET_INSPECTION_ONLY')

if __name__=='__main__':
    main()
