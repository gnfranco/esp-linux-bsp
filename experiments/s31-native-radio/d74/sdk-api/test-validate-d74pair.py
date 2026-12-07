import runpy
from pathlib import Path
f=runpy.run_path(str(Path(__file__).with_name("validate-d74pair.py")))["pair"]
n=dict(window_begin_us=100,window_end_us=400100,first_beacon_us=1000,last_beacon_us=9000,beacons=3)
def record(i,b,e,c,mpdu,end):
    return f"D74PAIR index={i} attempted=1 called=1 pre=1 post=1 status=0 begin_us={b} end_us={e} before={c} after={c} clk_pre=0038e7ff rst_pre=00000000 clk_post=0038e7ff rst_post=00000000 mpdu={mpdu} end={end} data=0 agc=0 brx=0 nrx=0"
def join(a,b,t="first=1000 second=5000 third=9000"):
    return a+"\n"+b+"\nD74PAIR_BEACONS "+t
a=record(0,2000,2100,1,121,112)
b=record(1,6000,6100,2,130,120)
assert f(join(a,b),n)
assert not f(join(a,record(1,6000,6100,2,121,112)),n)
assert not f(join(a,record(1,6000,6100,2,100,100)),n)
assert not f(join(a,record(1,6000,6100,2,65535,65535)),n)
assert not f(join(a,b,"first=1000 second=5000 third=0"),dict(n,beacons=2,last_beacon_us=5000))
assert not f(join(a,record(1,9000,9100,2,130,120)),n)
bad=[join(a,b).replace("index=1","index=0"),join(a,b).replace("rst_post=00000000","rst_post=00000100"),join(a,b).replace("status=0","status=1"),join(a,b).replace("before=2","before=1"),join(a,b).replace("first=1000","first=900"),join(a,b)+"\n"+a]
for s in bad:
    try: f(s,n)
    except ValueError: pass
    else: raise AssertionError(s)
print("D74PAIR_PARSER_PASS cases=12")
