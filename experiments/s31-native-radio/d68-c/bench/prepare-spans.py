#!/usr/bin/env python3
import hashlib, json, pathlib, struct
from pathlib import Path
BASE='552cbe46d4cba1382fda72bda243d79f3428644e34e48b47f6a0e9d9f34e2494'
def sha(data): return hashlib.sha256(data).hexdigest()
original=Path('full-backup.bin').read_bytes()
assert len(original)==16*1024*1024 and sha(original)==BASE
cfg=json.loads(Path('flasher_args.json').read_text())
assert cfg['extra_esptool_args']['chip']=='esp32s31'
assert cfg['flash_settings']=={'flash_mode':'dio','flash_size':'16MB','flash_freq':'80m'}
files={int(k,16):v for k,v in cfg['flash_files'].items()}
assert set(files)=={0x2000,0x8000,0x10000}
table=Path(files[0x8000]).read_bytes()
factory=[]
for i in range(0,len(table),32):
    entry=table[i:i+32]
    if len(entry)!=32 or entry[:2]!=b'\xaa\x50': break
    _,typ,sub,off,sz,label,flags=struct.unpack('<HBBII16sI',entry)
    if typ==0 and sub==0: factory.append((off,sz))
assert len(factory)==1 and factory[0][0]==0x10000
limits={0x2000:0x8000,0x8000:0x9000,0x10000:0x10000+factory[0][1]}
candidate=bytearray(original)
manifest=[]
for off,rel in sorted(files.items()):
    p=Path(rel)
    assert p.resolve().is_relative_to(Path.cwd()) and p.is_file()
    data=p.read_bytes()
    padded=data+b'\xff'*((-len(data))%4096)
    assert data and off%4096==0 and off+len(padded)<=limits[off]<=len(original)
    name=f'{off:06x}'
    rollback=original[off:off+len(padded)]
    for fn,blob in [(f'candidate-{name}.bin',padded),(f'rollback-{name}.bin',rollback)]:
        Path(fn).write_bytes(blob)
        manifest.append(f'{sha(blob)}  {fn}')
    candidate[off:off+len(padded)]=padded
Path('candidate-full.bin').write_bytes(candidate)
manifest.append(f'{sha(candidate)}  candidate-full.bin')
Path('SPAN-SHA256SUMS').write_text('\n'.join(manifest)+'\n')
print(f'candidate_sha256={sha(candidate)}')
print('flash spans:', ', '.join(f'{o:#x}:{len(Path(v).read_bytes()):#x}' for o,v in sorted(files.items())))
