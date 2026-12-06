#!/usr/bin/env python3
import importlib.util
from pathlib import Path
import contextlib, io
spec=importlib.util.spec_from_file_location('validator',Path(__file__).with_name('validate-reference.py'))
v=importlib.util.module_from_spec(spec); spec.loader.exec_module(v)
vec='5dc00000/ffff0000/91580002/ffffffff/ffffffff/ffff0000/c0000000/10201002/64646400/001be7ff/00000004/66660000/00780369/00200a61/2900e448/0000f7ff/00002004'
lines=['D68C idf=v6.2 phy=version-example chip_revision=0 xtal_hz=40000000 elf_sha256='+'a'*64+' primary=7 second=0 ps_set=ESP_OK ps_get=ESP_OK ps=0 bw_set=ESP_OK bw_get=ESP_OK bw=1']
for phase,b,e in [('PRE',1000,1010),('POST_RX',1100,1110),('POST_WINDOW',201120,201130)]:
    lines.append(f'D68C v1 phase={phase} begin_us={b} end_us={e} attempted=1ffff valid=1ffff reason=OK LOCK_UNKNOWN words={vec}')
lines.append('D68C meta index=0 state=0 channel=7 second=0 sig_len=234 dump_len=238 fc=128 reject_mask=00')
lines.append('D68C window_begin_us=1120 window_end_us=201120 enable_begin_us=1050 disable_begin_us=201140 disable_end_us=201150 first_beacon_us=3000 last_beacon_us=103000 bad_metadata=0 other_mgmt=2 beacons=2 saturated=0 timing_ok=1 vectors_ok=1 channel_ok=1')
ok='\n'.join(lines)+'\n'
with contextlib.redirect_stdout(io.StringIO()):
    assert v.validate(ok)['beacons']==2
    for old,new in [('beacons=2','beacons=0'),('first_beacon_us=3000','first_beacon_us=1000'),('valid=1ffff','valid=1fffe'),('phase=POST_RX','phase=PRE'),('primary=7','primary=6'),('window_end_us=201120','window_end_us=201119'),('saturated=0','saturated=1'),('phy=version-example','phy=unknown'),('words=5dc00000','words=ffffffff'),('LOCK_UNKNOWN','LOCKED'),('fc=128','fc=64'),('reject_mask=00','reject_mask=20'),('dump_len=238','dump_len=239')]:
        try: v.validate(ok.replace(old,new,1))
        except ValueError: pass
        else: raise AssertionError((old,new))
    try: v.validate(ok+'Guru Meditation\n')
    except ValueError: pass
    else: raise AssertionError('panic')
print('D68C_VALIDATOR_SYNTHETIC_PASS 15 cases')
