#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Link real entry for CPU-only, first-MMIO-fault test; not RF calibration."""
import hashlib
import pathlib
import re
import subprocess
import sys

home=pathlib.Path.home()
base=home/"deps/s31-research/wifi-first-20261127"
src=pathlib.Path(__file__).resolve().parent
out=pathlib.Path(sys.argv[1]).resolve()
out.mkdir(mode=0o700)
worker_flags=[]
if len(sys.argv) in (3,4):
    uapi=pathlib.Path(sys.argv[2]).resolve()/"include/uapi/linux/esp32s31-phy-worker.h"
    (out/"worker-uapi.h").write_bytes(uapi.read_bytes())
    worker_flags=["-DS31_WORKER_MEDIATED"]
    if len(sys.argv)==4:
        mode=sys.argv[3]
        if mode=="master-terminal":
            worker_flags.append("-DS31_WORKER_MASTER_TERMINAL")
            mode="rf-pwr"
        if mode=="regi2c-sw-timing":
            worker_flags.append("-DS31_WORKER_EXPIRY_WAIT=3")
            mode="rf-pwr"
        if mode=="rf-pwr":
            worker_flags.append("-DS31_WORKER_RF_PWR")
            mode="bias-vendor"
        if mode=="bias-vendor":
            worker_flags.append("-DS31_WORKER_BIAS_VENDOR")
            mode="bias-read"
        if mode=="bias-control":
            worker_flags.append("-DS31_WORKER_BIAS_CTRL")
            mode="bias-test"
        if mode=="bias-bit1":
            worker_flags.append("-DS31_WORKER_BIAS_BIT1")
            mode="bias-test"
        if mode=="bias-test":
            worker_flags.append("-DS31_WORKER_BIAS_TEST")
            mode="bias-read"
        if mode not in ("bb-clear","fe-off","freq-reset","xtal","rf-prefix","clock-audit","fe-clock","clock-pair","bias-read"): raise ValueError("mode")
        worker_flags.append("-DS31_WORKER_WRITE")
        if mode in ("fe-off","freq-reset","xtal","rf-prefix","clock-audit","fe-clock","clock-pair","bias-read"): worker_flags.append("-DS31_WORKER_FE_OFF")
        if mode in ("freq-reset","xtal","rf-prefix","clock-audit","fe-clock","clock-pair","bias-read"): worker_flags.append("-DS31_WORKER_FREQ")
        if mode in ("xtal","rf-prefix","clock-audit","fe-clock","clock-pair","bias-read"): worker_flags.append("-DS31_WORKER_XTAL")
        if mode in ("rf-prefix","clock-audit","fe-clock","clock-pair","bias-read"): worker_flags.append("-DS31_WORKER_RF_PREFIX")
        if mode in ("clock-audit","fe-clock","clock-pair","bias-read"): worker_flags.append("-DS31_WORKER_CLOCK_AUDIT")
        if mode in ("fe-clock","clock-pair","bias-read"): worker_flags.append("-DS31_WORKER_FE_CLOCK")
        if mode in ("clock-pair","bias-read"): worker_flags.append("-DS31_WORKER_CLOCK_PAIR")
        if mode=="bias-read": worker_flags.append("-DS31_WORKER_BIAS_READ")
elif len(sys.argv)!=2:
    raise ValueError("usage: OUTPUT [KERNEL_TREE]")
prefix=str(home/"toolchains/s31-linux-kernel-gcc-14.1.1/bin/riscv64-esp-linux-musl-")
closure=base/"phy-critical-hooks-01/repro-01/closure-overridden.o"
private=base/"codex-phy-entry-02/supervisor/components/esp_phy/include/esp_private/phy.h"
header=base/"phy-resource-sources-02/components/esp_phy/include/esp_phy_init.h"
data=base/"phy-critical-hooks-01/review/init-data-01"
manifest=base/"rom-sources.tsv"
pins={closure:"6b5fc17801fc6c47df50cda6dcf562a18a63c3e6f8a0a170af0917e26b5adcf3",
      private:"8c6ebdc8cf88b1d05dfd85c53c291a89a0d0b16b0cd90db9cc1eadfc08add4fd",
      header:"c872f340de7a88f306d8bca90697b03f86834c956ab13b1b3893294e12cf95f9",
      manifest:"ee1ac73f713526b2a5ac051d1f074b8a3f6a4ef39dd6a1755d1a5d8956a5659d",
      data/"rv32-0.o":"89471c942bb1aea042427d03f98d9f77d484adff28934a56291cefe4f073b3f2"}
for p,d in pins.items():
    if hashlib.sha256(p.read_bytes()).hexdigest()!=d: raise ValueError("pin "+str(p))
def run(tool,*args):
    return subprocess.check_output([prefix+tool,*map(str,args)],text=True,cwd=out)
(out/"cal-entry-decl.h").write_text(re.search(r"(?m)^int register_chipv7_phy\([^;]+\);",private.read_text())[0]+"\n")
maps={}
for row in manifest.read_text().splitlines():
    blob,name=row.split("\t");raw=(base/"rom-maps"/name).read_bytes()
    if hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=blob:
        raise ValueError("ROM pin")
    for n,v in re.findall(r"\b([A-Za-z_][A-Za-z_0-9]*)\s*=\s*(0x[0-9a-fA-F]+)\s*;",raw.decode()):
        maps.setdefault(n,set()).add(int(v,16))
names={x.split()[-1] for x in run("nm","-u",closure).splitlines()}
# Prefer native Linux libc and libgcc for ordinary services.
local={n for n in names if n.startswith(("pthread_","__"))}
local|={"abort","fflush","flockfile","funlockfile","memcpy","memset","sprintf","stderr","vfprintf"}
if not local<=names: raise ValueError("local inventory")
assign={}
for n in sorted(names-local):
    v=maps.get(n,set())
    if len(v)!=1: raise ValueError("ROM unresolved or ambiguous "+n)
    a=next(iter(v))
    if not (0x2f800000<=a<0x2f850000 or 0x2f07afb0<=a<0x2f080000): raise ValueError("ROM range "+n)
    assign[n]=a
(out/"rom.ld").write_text("".join(f"{n} = 0x{v:08x};\n" for n,v in assign.items()))
run("objcopy","--remove-section=.eh_frame","--remove-section=.rela.eh_frame",closure,out/"closure-test.o")
arch=["-march=rv32imafc","-mabi=ilp32f"]
run("gcc",*arch,"-std=c11","-O2","-Wall","-Wextra","-Werror","-static","-no-pie","-mno-relax","-pthread",
    *worker_flags,"-I"+str(out),"-I"+str(data/"include"),"-I"+str(header.parent),
    src/"phy-real-entry-guard.c",out/"closure-test.o",data/"rv32-0.o",
    "-Wl,--no-relax,-Map,guard.map",*[f"-Wl,--defsym={n}=0x{v:08x}" for n,v in assign.items()],
    "-o",out/"guard-rv32")
if run("nm","-u",out/"guard-rv32").strip(): raise ValueError("undefined")
dis=run("objdump","-d","--disassemble=register_chipv7_phy",out/"guard-rv32")
(out/"entry.dis").write_text(dis)
symbols=run("nm","-S",out/"guard-rv32")
m=re.search(r"(?m)^([0-9a-f]+) [0-9a-f]+ T register_chipv7_phy$",symbols)
if not m: raise ValueError("real entry missing")
pc=int(m[1],16)+0x6c
if not re.search(rf"(?m)^\s*{pc:x}:\s+c1872783\s+lw",dis): raise ValueError("first fault PC mismatch")
if not re.search(rf"(?m)^\s*{pc+12:x}:\s+c0f72c23\s+sw",dis): raise ValueError("store guard PC mismatch")
if "-DS31_WORKER_WRITE" in worker_flags:
    m=re.search(r"(?m)^([0-9a-f]+) [0-9a-f]+ T phy_force_txrx_off_new$",symbols)
    if not m: raise ValueError("FE entry missing")
    fe=int(m[1],16)
    fd=run("objdump","-d","--disassemble=phy_force_txrx_off_new",out/"guard-rv32")
    expected=((0x32,"8904a703"),(0x4a,"88e4a823"))
    if "-DS31_WORKER_FE_OFF" in worker_flags:
        expected+=((0x56,"8904a783"),(0x68,"88f4a823"))
    for off,insn in expected:
        if not re.search(rf"(?m)^\s*{fe+off:x}:\s+{insn}\s+",fd): raise ValueError("FE PC mismatch")
    (out/"fe-entry.dis").write_text(fd)
if "-DS31_WORKER_FREQ" in worker_flags:
    for off,sym in ((0x88,"phy_freq_module_resetn"),(0x90,"phy_dis_hw_set_freq"),(0x98,"phy_i2c_master_reset")):
        if not re.search(rf"(?m)^\s*{pc-0x6c+off:x}:\s+[0-9a-f]+\s+jalr\s+.*<{sym}>",dis):
            raise ValueError("ROM call site "+sym)
    m=re.search(r"(?m)^([0-9a-f]+) [0-9a-f]+ T phy_get_xtal_freq$",symbols)
    if not m: raise ValueError("XTAL entry missing")
    xd=run("objdump","-d","--disassemble=phy_get_xtal_freq",out/"guard-rv32")
    if not re.search(rf"(?m)^\s*{int(m[1],16)+0x2a:x}:\s+571c\s+lw",xd):
        raise ValueError("XTAL guard")
    (out/"xtal-entry.dis").write_text(xd)
    if "-DS31_WORKER_XTAL" in worker_flags:
        if not re.search(rf"(?m)^\s*{int(m[1],16)+0x3a:x}:\s+d708\s+sw",xd):
            raise ValueError("XTAL store guard")
        if not re.search(rf"(?m)^\s*{pc-0x6c+0xf6:x}:\s+800a2783\s+lw",dis):
            raise ValueError("pre-RF guard")
        if "-DS31_WORKER_RF_PREFIX" in worker_flags:
            if not re.search(rf"(?m)^\s*{pc-0x6c+0x102:x}:\s+80fa2023\s+sw",dis):
                raise ValueError("pre-RF store guard")
            m=re.search(r"(?m)^([0-9a-f]+) [0-9a-f]+ T phy_rf_init$",symbols)
            if not m: raise ValueError("RF init entry")
            rd=run("objdump","-d","--disassemble=phy_rf_init",out/"guard-rv32")
            if not re.search(rf"(?m)^\s*{int(m[1],16)+0xa:x}:\s+[0-9a-f]+\s+jalr\s+.*<phy_open_fe_bb_clk>",rd):
                raise ValueError("RF init ROM boundary")
            (out/"rf-init.dis").write_text(rd)
if "-DS31_WORKER_BIAS_VENDOR" in worker_flags:
    def entry(name):
        match=re.search(rf"(?m)^([0-9a-f]+) [0-9a-f]+ T {name}$",symbols)
        if not match:
            raise ValueError("vendor boundary symbol "+name)
        return int(match[1],16)

    def expect(name, listing, checks):
        address=entry(name)
        for offset, pattern in checks:
            if not re.search(rf"(?m)^\s*{address+offset:x}:\s+{pattern}",listing):
                raise ValueError(f"vendor boundary {name}+{offset:#x}")

    bias_dis=run("objdump","-d","--disassemble=phy_bias_reg_set",out/"guard-rv32")
    pmu_dis=run("objdump","-d","--disassemble=phy_open_i2c_xpd_new",out/"guard-rv32")
    expect("phy_rf_init",rd,(
        (0xa,r"[0-9a-f]{8}\s+jalr\s+.*# 2f80131c <phy_open_fe_bb_clk>"),
        (0xe,r"4505\s+li\s+a0,1$"),
        (0x14,r"[0-9a-f]{8}\s+jalr\s+.*# 2f801420 <phy_bbpll_cal>"),
        (0x18,r"4505\s+li\s+a0,1$"),
        (0x1e,rf"[0-9a-f]{{8}}\s+jalr\s+.*# {entry('phy_bias_reg_set'):x} <phy_bias_reg_set>"),
        (0x22,r"4505\s+li\s+a0,1$"),
        (0x28,rf"[0-9a-f]{{8}}\s+jalr\s+.*# {entry('phy_open_i2c_xpd_new'):x} <phy_open_i2c_xpd_new>"),
    ))
    expect("phy_bias_reg_set",bias_dis,(
        (0x2,r"0af00693\s+li\s+a3,175$"),
        (0x6,r"4601\s+li\s+a2,0$"),
        (0x8,r"4585\s+li\s+a1,1$"),
        (0xa,r"06a00513\s+li\s+a0,106$"),
        (0x14,r"[0-9a-f]{8}\s+jalr\s+.*# 2f8012f4 <phy_i2c_writeReg>"),
        (0x18,r"40b2\s+lw\s+ra,12\(sp\)$"),
        (0x1a,r"07f00693\s+li\s+a3,127$"),
        (0x1e,r"4605\s+li\s+a2,1$"),
        (0x20,r"4585\s+li\s+a1,1$"),
        (0x22,r"06a00513\s+li\s+a0,106$"),
        (0x2c,r"[0-9a-f]{8}\s+jr\s+.*# 2f8012f4 <phy_i2c_writeReg>"),
    ))
    expect("phy_open_i2c_xpd_new",pmu_dis,(
        (0,r"1141\s+addi\s+sp,sp,-16$"),
        (2,r"c606\s+sw\s+ra,12\(sp\)$"),
        (4,r"c51d\s+beqz\s+a0,"),
        (6,r"207047b7\s+lui\s+a5,0x20704$"),
        (0xa,r"1847a703\s+lw\s+a4,388\(a5\) # 20704184 "),
    ))
    (out/"bias-entry.dis").write_text(bias_dis)
    (out/"pmu-entry.dis").write_text(pmu_dis)
if "single-float ABI" not in run("readelf","-h",out/"guard-rv32"): raise ValueError("ABI")
# Ensure every ELF load is ordinary private user memory, not a radio or ROM mapping.
loads=[line.split() for line in run("readelf","-lW",out/"guard-rv32").splitlines()
       if line.strip().startswith("LOAD ")]
if len(loads)!=2 or any(int(x[2],16)<0x10000 or int(x[2],16)+int(x[5],16)>0x100000
                        or ("W" in x[6:-1] and "E" in x[6:-1]) for x in loads):
    raise ValueError("unexpected load mapping")
for n in ("phy_i2c_enter_critical","phy_i2c_exit_critical","phy_enter_critical","phy_exit_critical"):
    if not re.search(rf"(?m)^[0-9a-f]+ [0-9a-f]+ T {n}$",symbols):
        raise ValueError("missing strong callback "+n)
if not re.search(r"(?m)^[0-9a-f]+ 0*80 R phy_init_data$",symbols):
    raise ValueError("init data ABI")
if len(assign)!=122:
    raise ValueError("ROM inventory changed")
print("S31_REAL_ENTRY_LINK_PASS",len(assign),"ROM assignments; first guarded PC",hex(pc))
run("strip","-o",out/"guard-rv32-stripped",out/"guard-rv32")
with (out/"guard-rv32.gz").open("xb") as f:
    subprocess.run(["gzip","-n","-9","-c",str(out/"guard-rv32-stripped")],stdout=f,check=True)
for p in ("guard-rv32-stripped","guard-rv32.gz"):
    print(p,hashlib.sha256((out/p).read_bytes()).hexdigest())
print("RF_EXECUTION_ALLOWED=false")
