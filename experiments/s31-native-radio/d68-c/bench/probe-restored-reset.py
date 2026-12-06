#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
import importlib.util, pathlib, re, subprocess, sys
import serial, time
root=pathlib.Path(__file__).resolve().parent/"helpers"
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
h=load("helper",root/"s31-native-timer-binding-20261127/run-uart-v4.py")
q=load("capture",root/"s31-global-dma-pool-stats-20261127/pool-stats-qa-v9.py")
def require(v,why):
    if not v: raise RuntimeError(why)
require(len(sys.argv)==2 and sys.argv[1] in ("candidate","restored"),"profile")
candidate=sys.argv[1]=="candidate"
a=subprocess.run(["fuser","/dev/ttyUSB0"],capture_output=True)
require(a.returncode==1 and not a.stdout and not a.stderr,"UART not free")
raw=open("restored-reset.uart","wb",buffering=0)
class CapturingSerial(serial.Serial):
    def read(self,*args,**kwargs):
        data=super().read(*args,**kwargs)
        raw.write(data)
        self.observed = (getattr(self, 'observed', b'') + data)[-8192:]
        if re.search(rb'Unable to handle kernel|Oops \[|Kernel panic', self.observed):
            raise RuntimeError('kernel fault during boot or probe')
        return data
s=CapturingSerial(port=None,baudrate=115200,timeout=.15,write_timeout=5,exclusive=True)
s.port="/dev/ttyUSB0";s.dtr=s.rts=False
mounted=False
def run(cmd,seconds=25,check=True):
    try:
        out,rc=q.capture_command(s,cmd,seconds=seconds,paced=True)
    except q.ConsoleCaptureError as e:
        print("PARTIAL",e.partial,flush=True);raise
    print(out.strip(),"RC",rc,flush=True)
    if check: require(rc==0,"target command failed")
    return out,rc
try:
    s.open();s.dtr=False;s.rts=True;time.sleep(.1);s.rts=False;h.shell(s)
    out,_=run("uname -m; uname -r; cat /sys/devices/system/cpu/online; grep \" / \" /proc/mounts")
    require("riscv32" in out.splitlines() and "0-1" in out.splitlines() and " / cramfs ro" in out and any(x.startswith("6.18") for x in out.splitlines()),"unexpected profile")
    out,rc=run("dmesg | grep s31-dma-arena:",check=False)
    lines=[x for x in out.splitlines() if re.search(r"^\[.*\]\s+s31-dma-arena:",x)]
    if candidate:
        require(rc==0 and len(lines)==1 and lines[0].endswith("s31-dma-arena: PASS bytes=16384 floor_pages=48"),"arena result not PASS")
        out,rc=run("grep -q \" /sys/kernel/debug debugfs \" /proc/mounts",check=False)
        if rc:
            run("! grep -q \" /sys/kernel/debug \" /proc/mounts && mount -t debugfs -o ro debugfs /sys/kernel/debug")
            mounted=True
        out,_=run("cat /sys/kernel/debug/dma_global_pool_stats")
        stats=q.parse_stats(out)
        require(stats["allocation_failures"]==0 and stats["peak_pages"]>=4,"unexpected pool statistics")
        print("POOL_ACCOUNTING_PASS",stats,flush=True)
    else:
        require(rc==1 and not lines,"candidate marker on restored kernel")
    time.sleep(8)
    out,_=run("cat /proc/sys/kernel/random/boot_id; grep '^isa' /proc/cpuinfo")
    ids=re.findall(r"(?m)^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$",out)
    require(len(ids)==1 and sum(x.startswith("isa") and "rv32imac_" in x for x in out.splitlines())==2,"boot identity or ISA")
    pathlib.Path("boot-id").write_text(ids[0]+"\n")
    out,_=run("dmesg",seconds=30)
    require(not re.search(r"(?im)^(?:\[.*?\]\s*)?(?:BUG:|Oops:|Kernel panic|Unable to handle kernel|WARNING: CPU:|soft lockup)",out),"kernel fault log")
    require("retaining 64-byte DMA cache alignment" in out and "DMA cache ops registered" in out,"DMA alignment marker missing")
    require("DWC OTG Controller" in out and "USB hub found" in out,"USB controller/root hub missing")
    usb_log=out
    out,_=run("test -d /sys/bus/usb/devices/usb1 && echo USB_ROOT_PRESENT; test -b /dev/sda && echo USB_BLOCK_PRESENT || echo USB_BLOCK_ABSENT")
    require("USB_ROOT_PRESENT" in out.splitlines(),"USB root absent")
    if "USB_BLOCK_PRESENT" in out.splitlines():
        require("Attached SCSI removable disk" in usb_log and "new high-speed USB device" in usb_log,"USB enumeration missing")
        out,_=run("cat /sys/block/sda/size; cat /sys/block/sda/device/model; cat /sys/bus/usb/devices/1-1/speed")
        require("480" in out.splitlines(),"USB speed not confirmed")
        print("USB_HS_ENUMERATION_PASS",flush=True)
    else:
        require("USB_BLOCK_ABSENT" in out.splitlines(),"USB block status absent")
        print("USB_EXTERNAL_STORAGE_NOT_TESTED",flush=True)
    out,_=run("test -d /sys/class/net/eth0 && echo ETH0_PRESENT; cat /sys/devices/system/cpu/online")
    require("ETH0_PRESENT" in out.splitlines() and "0-1" in out.splitlines(),"post-test profile")
finally:
    try:
        if mounted: run("umount /sys/kernel/debug")
    finally:
        s.close();raw.close()
print("ARENA_HARDWARE_PASS" if candidate else "RESTORED_RUNTIME_PASS",flush=True)
