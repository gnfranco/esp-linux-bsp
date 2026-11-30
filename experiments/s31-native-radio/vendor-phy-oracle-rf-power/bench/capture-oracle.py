#!/usr/bin/env python3
import pathlib, re, time
import serial
p=pathlib.Path("oracle.uart")
data=bytearray()
s=serial.Serial(port=None, baudrate=115200, timeout=.15, exclusive=True)
s.port="/dev/ttyUSB0"
s.dtr=s.rts=False
with p.open("wb",buffering=0) as f:
    try:
        s.open()
        s.dtr=False
        s.rts=True
        time.sleep(.1)
        s.rts=False
        deadline=time.monotonic()+35
        while time.monotonic()<deadline:
            chunk=s.read(4096)
            f.write(chunk)
            data.extend(chunk)
            if data.count(b"S31_ORACLE_BEGIN")>1:
                raise RuntimeError("unexpected repeated initialization")
            if re.search(rb"(?im)(Guru Meditation|assert failed:|abort\(\) was called|panic'ed)",data):
                raise RuntimeError("reference panic")
            if re.search(rb"S31_ORACLE_END[^\r\n]*[\r\n]",data):
                break
        else:
            raise RuntimeError("reference timed out")
    finally:
        s.close()
text=data.decode("utf-8","replace")
lines=[x.strip() for x in text.splitlines() if x.startswith(("S31_ORACLE","S31_BIAS_CALL","S31_WIFI","S31_POWER"))]
print("\n".join(lines),flush=True)
ends=[x for x in lines if x.startswith("S31_ORACLE_END")]
assert len(ends)==1 and re.fullmatch(r"S31_ORACLE_END calls=1 bias_calls=2 mode=2 result=0",ends[0]),"unexpected oracle result"
phases=["entry","return","bias-entry-1","bias-return-1","bias-entry-2","bias-return-2"]
snapshots=[x for x in lines if re.match(r"S31_ORACLE (?:entry|return|bias-entry-[0-9]+|bias-return-[0-9]+) ",x)]
assert len(snapshots)==6,"snapshot count"
times={}
for line, phase in zip(snapshots,phases):
    fields=dict(re.findall(r"(\w+)=([0-9a-f]+)",line))
    assert line.startswith("S31_ORACLE "+phase+" "),line
    assert set(fields)=={"us","lp","clk0","clk1","pmu1c","pmu208","ana_valid","ctrl0","ctrl1","conf1","conf2","fe400","fe800"},line
    assert fields["ana_valid"]=="1",line
    assert int(fields["lp"],16)&4 and int(fields["clk1"],16)&0x38e5ff==0x38e5ff,line
    times[phase]=int(fields["us"])
assert 0<times["entry"]<=times["bias-entry-1"]<=times["bias-return-1"]<=times["return"]<=times["bias-entry-2"]<=times["bias-return-2"],times
pairs=[x for x in lines if x.startswith("S31_BIAS_CALL")]
assert len(pairs)==2,pairs
for i,line in enumerate(pairs,1):
    assert re.fullmatch(r"S31_BIAS_CALL idx="+str(i)+r" in_cal="+str(int(i==1))+r" caller=[0-9a-f]{8}",line),line
for marker in ("S31_WIFI_INIT_PASS","S31_WIFI_START_PASS","S31_WIFI_STOP_DEINIT_PASS"):
    assert lines.count(marker)==1,marker
power_end=[x for x in lines if x.startswith("S31_POWER_END")]
assert len(power_end)==1
n=int(re.fullmatch(r"S31_POWER_END calls=(\d+)",power_end[0])[1])
assert 1<=n<=8
power_calls=[x for x in lines if x.startswith("S31_POWER_CALL")]
assert len(power_calls)==n
power_samples=[x for x in lines if re.match(r"S31_POWER \d+ (entry|return) ",x)]
assert len(power_samples)==2*n
cal=[]
for i in range(1,n+1):
    m=re.fullmatch(r"S31_POWER_CALL idx=(\d+) in_cal=([01]) arg=(\d+) caller=([0-9a-f]{8})",power_calls[i-1])
    assert m and int(m[1])==i
    pair=[]
    for j,phase in enumerate(("entry","return")):
        line=power_samples[(i-1)*2+j]
        assert line.startswith(f"S31_POWER {i} {phase} ")
        fields=dict(re.findall(r"(\w+)=([0-9a-f]+)",line))
        assert set(fields)=={"us","rf","ck0","ck1","ck2","ck3","hp","peri","ctrl1","conf1","conf2"}
        pair.append(fields)
    a,b=pair
    assert int(a["us"])<int(b["us"])
    if m[2]=="1" and m[3]=="1":
        cal.append((a,b))
assert len(cal)==1,cal
a,b=cal[0]
assert int(b["rf"],16)&0xffff0000==0xffff0000
assert int(b["peri"],16)&0xc0000000==0xc0000000
assert int(a["us"])>=times["bias-return-1"] and int(b["us"])<=times["return"]
print("S31_POWER_CALIBRATION_PAIR_PASS",flush=True)
print("ORACLE_REFERENCE_PASS",flush=True)
