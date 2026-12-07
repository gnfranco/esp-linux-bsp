import runpy
from pathlib import Path
f=runpy.run_path(str(Path(__file__).with_name("validate-d74first.py")))["first"]
n=dict(window_begin_us=100,window_end_us=400100,first_beacon_us=1000,last_beacon_us=9000,beacons=2)
raw="D74FIRST_RAW attempted=1 called=1 pre=1 post=1 begin_us=1900 end_us=1910 before=1 after=1 clk_pre=0038e7ff rst_pre=00000000 clk_post=0038e7ff rst_post=00000000 addr=2010430c word=abcd0019"
sdk="D74FIRST_SDK attempted=1 called=1 pre=1 post=1 status=0 begin_us=1920 end_us=1940 before=1 after=1 clk_pre=0038e7ff rst_pre=00000000 clk_post=0038e7ff rst_post=00000000 mpdu=25 end=25 data=0 agc=0 brx=0 nrx=0"
tail="D74FIRST_BEACONS first=1000 second=9000 third=0"
s=raw+"\n"+sdk+"\n"+tail
assert f(s,n)
assert not f(s.replace("abcd0019","abcd0018"),n)
assert not f(s.replace("abcd0019","abcd0000").replace("mpdu=25","mpdu=0"),n)
assert not f(s.replace("second=9000","second=0"),dict(n,beacons=1,last_beacon_us=1000))
bad=[s.replace("2010430c","20104310"),s.replace("pre=1","pre=0",1),s.replace("clk_post=0038e7ff","clk_post=0038e7fe",1),s.replace("before=1","before=2",1),s.replace("abcd0019","ffffffff"),s.replace("begin_us=1900","begin_us=999"),s.replace("begin_us=1920","begin_us=1800"),s.replace("begin_us=1920 end_us=1940","begin_us=3000 end_us=3010"),s+"\n"+raw,s.replace("status=0","status=1")]
for case in bad:
    try: f(case,n)
    except ValueError: pass
    else: raise AssertionError(case)
print("D74FIRST_PARSER_PASS cases=14")
