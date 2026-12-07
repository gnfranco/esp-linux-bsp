import runpy
from pathlib import Path
f=runpy.run_path(str(Path(__file__).with_name("validate-d74bridge.py")))["bridge"]
n=dict(window_begin_us=100,window_end_us=400100,first_beacon_us=1000,last_beacon_us=9000,beacons=3)
def record(i,b,e,c,mpdu):
    return f"D74PAIR index={i} attempted=1 called=1 pre=1 post=1 status=0 begin_us={b} end_us={e} before={c} after={c} clk_pre=0038e7ff rst_pre=00000000 clk_post=0038e7ff rst_post=00000000 mpdu={mpdu} end={mpdu} data=0 agc=0 brx=0 nrx=0"
pair=record(0,2000,2100,1,6)+"\n"+record(1,6000,6100,2,25)+"\nD74PAIR_BEACONS first=1000 second=5000 third=9000\n"
raw="D74BRIDGE attempted=1 called=1 pre=1 post=1 begin_us=5900 end_us=5910 before=2 after=2 clk_pre=0038e7ff rst_pre=00000000 clk_post=0038e7ff rst_post=00000000 addr=2010430c word=abcd0019"
assert f(pair+raw,n)
assert not f(pair+raw.replace("abcd0019","abcd0018"),n)
assert not f(pair+raw.replace("after=2","after=3"),n)
bad=[raw.replace("2010430c","20104310"),raw.replace("pre=1","pre=0"),raw.replace("clk_post=0038e7ff","clk_post=0038e7fe"),raw.replace("before=2","before=1"),raw.replace("abcd0019","ffffffff"),raw.replace("begin_us=5900","begin_us=4999"),raw.replace("begin_us=5900 end_us=5910","begin_us=4900 end_us=4901"),raw+"\n"+raw]
for s in bad:
    try: f(pair+s,n)
    except ValueError: pass
    else: raise AssertionError(s)
print("D74BRIDGE_PARSER_PASS cases=11")
