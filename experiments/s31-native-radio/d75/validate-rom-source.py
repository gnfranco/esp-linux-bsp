# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import re, struct, sys
s=Path(sys.argv[1]).read_text()
assert s.count("D75_ROM_CHIP 00000020 ECO 00000000")==1
assert s.count("D75_ROM_READ_COMPLETE")==1
entry,raw=map(lambda x:int(x,16),re.findall(r"^D75_ROM_ENTRY ([a-f0-9]+) ([a-f0-9]+)$",s,re.M)[0])
assert entry==0x2f80145c and raw&0xfff==0x06f
entries=re.findall(r"^D75_ROM_TARGET ([a-f0-9]+) ([a-f0-9]+)$",s,re.M)
assert len(entries)==1
ent,target=map(lambda x:int(x,16),entries[0])
imm=((raw>>31)<<20)|(((raw>>12)&255)<<12)|(((raw>>20)&1)<<11)|(((raw>>21)&1023)<<1)
if imm&(1<<20): imm-=1<<21
assert ent==entry and target==entry+imm
words=[tuple(int(x,16) for x in row) for row in re.findall(r"^D75_ROM_WORD ([a-f0-9]+) ([a-f0-9]+) ([a-f0-9]+)$",s,re.M)]
base=target&~3
assert len(words)==33 and all(e==entry and a==base+4*i for i,(e,a,v) in enumerate(words))
data=b''.join(struct.pack("<I",v) for e,a,v in words)
Path("rxmode-rom.bin").write_bytes(data[target-base:])
print(f"D75_ROM_SOURCE_VALID entry={entry:08x} target={target:08x} words={len(words)}")
