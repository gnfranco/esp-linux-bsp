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
lines=[x.strip() for x in text.splitlines() if x.startswith(("S31_ORACLE","S31_BIAS_CALL","S31_WIFI","S31_POWER","S31_TRACE","S31_PBUS"))]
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

# Direct call-site return addresses are pinned to this linked ELF.
expected = [
    ("phy_pbus_clear_reg", "4001105c"),
    ("phy_i2c_clk_sel", "40011062"),
    ("phy_i2c_bbpll_set", "40011068"),
    ("phy_adc_rate_set", "4001106e"),
    ("phy_i2cmst_reg_init", "40011076"),
    ("phy_pwdet_reg_init", "4001107a"),
    ("phy_fe_reg_init", "4001107e"),
    ("phy_tsens_read_init", "40011088"),
    ("phy_tx_pwctrl_bg_init", "4001108c"),
    ("phy_i2c_rc_cal_set", "40011096"),
    ("phy_filter_dcap_set", "4001109c"),
    ("phy_i2c_init1", "400110b4"),
    ("phy_rfpll_chgp_cal", "400110b8"),
]
end = [x for x in lines if x.startswith("S31_TRACE_END ")]
assert len(end)==1
n=int(re.fullmatch(r"S31_TRACE_END count=(\d+)",end[0])[1])
assert 13<=n<=64
calls=[re.fullmatch(r"S31_TRACE idx=(\d+) name=(\w+) caller=([0-9a-f]{8}) args=([0-9a-f]{8})/([0-9a-f]{8})/([0-9a-f]{8}) ret=([0-9a-f]{8}) done=1",x) for x in lines if x.startswith("S31_TRACE idx=")]
assert len(calls)==n and all(calls)
assert [int(m[1]) for m in calls]==list(range(1,n+1))
snap=[x for x in lines if re.match(r"S31_POWER \d+ trace-(entry|return) ",x)]
assert len(snap)==2*n
direct=[]
prev=0
for m in calls:
    i=int(m[1])
    pair=[]
    for j,phase in enumerate(("trace-entry","trace-return")):
        line=snap[(i-1)*2+j]
        assert line.startswith(f"S31_POWER {i} {phase} ")
        fields=dict(re.findall(r"(\w+)=([0-9a-f]+)",line))
        assert set(fields)=={"us","rf","ck0","ck1","ck2","ck3","hp","peri","ctrl1","conf1","conf2"}
        pair.append(fields)
    a,b=pair
    assert int(a["us"])<=int(b["us"])
    if (m[2],m[3]) in expected:
        direct.append((m[2],m[3]))
        assert times["bias-return-1"]<=int(a["us"])<=int(b["us"])<=times["return"]
        assert int(a["us"])>=prev
        prev=int(b["us"])
        assert int(a["rf"],16)&0xffff0000==0xffff0000
        assert int(b["rf"],16)&0xffff0000==0xffff0000
        print("S31_DIRECT_RF_STAGE",m[2], "elapsed_us="+str(int(b["us"])-int(a["us"])), "latch="+a["ctrl1"]+"/"+b["ctrl1"], "cfg="+a["conf1"]+"/"+b["conf1"],"route="+a["conf2"]+"/"+b["conf2"],flush=True)
assert direct==expected,direct
print("S31_RFPLL_REFERENCE_SEQUENCE_PASS",flush=True)

# Pinned ECO0 phy_pbus_rd() mapping. These are observed fields, not proof
# of independent override storage. Selector 5 aliases both requested banks.
assert lines.count("S31_PBUS_END calls=1")==1
obs=[x for x in lines if x.startswith(("S31_PBUS before ","S31_PBUS after "))]
assert len(obs)==2 and obs[0].startswith("S31_PBUS before ") and obs[1].startswith("S31_PBUS after ")
mapping={(0,1):(0x8a0,18),(0,2):(0x8a0,9),(1,1):(0x894,9),(1,2):(0x894,0),
         (2,1):(0x898,0),(2,2):(0x89c,18),(3,1):(0x89c,9),(3,2):(0x89c,0),
         (4,1):(0x8a0,0),(4,2):(0x8a4,18),(5,1):(0x8a4,9),(5,2):(0x8a4,9)}
expected={0x854,0x858,0x85c,0x860,0x864,0x868,0x884,0x88c,0x890,0x894,0x898,0x89c,0x8a0,0x8a4}
words=[]
for line in obs:
    assert "valid=1 stable=1" in line,line
    raw={int(k,16):int(v,16) for k,v in re.findall(r" ([0-9a-f]{3})=([0-9a-f]{8})",line)}
    assert set(raw)==expected and all(v!=0xffffffff for v in raw.values()),line
    assert not raw[0x884]&2 and not raw[0x890]&(1<<31),line
    words.append(raw)
    vals={k:(raw[off]>>shift)&0x1ff for k,(off,shift) in mapping.items()}
    print("S31_PBUS_FIELDS",line.split()[1],vals,flush=True)
print("S31_PBUS_CHANGED_WORDS",{hex(k):(hex(words[0][k]),hex(words[1][k])) for k in sorted(expected) if words[0][k]!=words[1][k]},flush=True)
print("S31_PBUS_REFERENCE_OBSERVE_PASS",flush=True)

# Independent validation of all six trial snapshots, including full inverse.
assert lines.count("S31_PBUS_INVERSE_END done=1")==1
inv=[x for x in lines if re.match(r"S31_PBUS inverse-[0-5] ",x)]
assert len(inv)==6
states=[]
for j,line in enumerate(inv):
    assert line.startswith(f"S31_PBUS inverse-{j} valid=1 stable=1 "),line
    raw={int(k,16):int(v,16) for k,v in re.findall(r" ([0-9a-f]{3})=([0-9a-f]{8})",line)}
    assert set(raw)==expected and all(v!=0xffffffff for v in raw.values())
    states.append(raw)
assert states[0]==states[5]==words[0]
for j,(latch,mode,target) in enumerate([(0x5ffa0000,0x3ff87fff,0),(0x5ffa0001,0x3bf87fff,0),(0x5ffac009,0x3bf87fff,0x100),(0x5ffa8009,0x3bf87fff,0),(0x5ffa8008,0x3ff87fff,0),(0x5ffa0000,0x3ff87fff,0)]):
    want=states[0].copy()
    want.update({0x884:latch,0x88c:mode,0x890:0x40800a50 if 1<=j<=3 else 0x00800a50,0x898:target})
    assert states[j]==want,(j,states[j],want)
print("S31_PBUS_INVERSE_REFERENCE_PASS",flush=True)
