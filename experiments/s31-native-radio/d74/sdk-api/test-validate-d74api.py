import runpy
from pathlib import Path
p=Path(__file__).with_name("validate-d74api.py")
f=runpy.run_path(str(p))["observe"]
n=dict(window_begin_us=100, window_end_us=400100, first_beacon_us=1000, last_beacon_us=10000, beacons=2)
s="D74API attempted=1 called=1 pre=1 post=1 status=0 begin_us=2000 end_us=2100 before=1 after=1 clk_pre=0038e7ff rst_pre=00000000 clk_post=0038e7ff rst_post=00000000 mpdu=3 end=6 data=0 agc=0 brx=0 nrx=0"
assert f(s,n)[1]
assert not f(s,dict(n,beacons=1,last_beacon_us=1000))[1]
bad=[s.replace("called=1","called=0"),s.replace("pre=1","pre=0"),s.replace("rst_post=00000000","rst_post=00000100"),s.replace("clk_pre=0038e7ff","clk_pre=0038e1ff"),s.replace("status=0","status=1"),s.replace("before=1","before=0"),s.replace("end_us=2100","end_us=3101"),s.replace("agc=0","agc=1024"),s+"\n"+s,s.replace("begin_us=2000","begin_us=999")]
for line in bad:
    try: f(line,n)
    except ValueError: pass
    else: raise AssertionError(line)
print("D74API_PARSER_PASS positive=2 negative=10")
