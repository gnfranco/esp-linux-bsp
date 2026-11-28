#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exact static callsite evidence, not an exhaustive call graph or execution gate."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess as sp

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("closure",type=Path)
p.add_argument("wifi_header",type=Path)
p.add_argument("caps",type=Path)
p.add_argument("cross_prefix")
a=p.parse_args()
def require(test,reason):
    if not test: raise ValueError(reason)
def blob(path,expected):
    b=path.read_bytes()
    require(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==expected,"Git blob "+str(path))
    return b.decode()
require(hashlib.sha256(a.closure.read_bytes()).hexdigest()=="1a3a30b511390c1618dbff01cb147ac8e9fc11185230665e7c49240836658fac","closure")
header=blob(a.wifi_header,"6047ad67a1f54a561199e81e0a63eef2ae98e0db")
require(re.search(r"typedef struct\s*\{\s*QueueHandle_t handle;[^\n]*\n\s*void \*storage;[^\n]*\n\}\s*wifi_static_queue_t;",header),"wrapper layout")
caps=blob(a.caps,"53e2aec61a3cc50356e52696e5dca0dc40c00f71")
for name in ("SOC_MODEM_CLOCK_IS_INDEPENDENT","SOC_PHY_CALIBRATION_CLOCK_IS_INDEPENDENT","SOC_MODEM_APB_CLOCK_IS_INDEPENDENT","SOC_PM_SUPPORT_MODEM_PD","SOC_PM_SUPPORT_MODEM_CLOCK_DOMAIN_ICG"):
    require(re.search(r"(?m)^#define\s+"+name+r"\s+\(?1\)?(?:\s|$)",caps),name)
require(not re.search(r"(?m)^#define\s+SOC_PM_MODEM_PD_BY_SW\b",caps),"software PD macro unexpectedly defined")
def dis(name):
    s=sp.check_output([a.cross_prefix+"objdump","-dr","--section=.text."+name,str(a.closure)],text=True)
    require(f"00000000 <{name}>:" in s,"function "+name)
    return s
def instruction(s,off,code):
    require(re.search(r"(?m)^\s*"+off+r":\s+"+code+r"\s",s),"instruction "+off+" "+code)
def relocation(s,off,name,kind="CALL"):
    require(re.search(r"(?m)^\s*"+off+r":\s+R_RISCV_"+kind+r"\s+"+re.escape(name)+r"\s*$",s),"relocation "+name)
s=dis("wifi_init_in_caller_task")
relocation(s,"80","misc_nvs_init")
relocation(s,"8c","ic_create_wifi_task")
s=dis("ic_create_wifi_task")
relocation(s,"0","pp_create_task")
s=dis("pp_create_task")
for off,code in (("1e","0a87a783"),("56","0987a783"),("84","17c7a783"),("8e","45a1"),
                 ("90","0c800513"),("94","1787a783"),("98","9782"),("bc","411c"),
                 ("116","5bdc"),("12e","0907ab03"),("140","0a87a783"),("148","ffe50713"),("164","9b02")):
    instruction(s,off,code)
relocation(s,"c6","xphyQueue","LO12_S")
relocation(s,"150","ppTask","HI20")
relocation(s,"132","config_get_wifi_task_stack_size")
s=dis("pp_delete_task")
relocation(s,"3e","pp_delete_task_manually")
relocation(s,"4a","pp_post")
s=dis("misc_nvs_load")
instruction(s,"64","53dc");instruction(s,"66","cf9d");instruction(s,"74","1247a783")
s=dis("wifi_log")
for off,code in (("32","1507a703"),("54","14c7aa03"),("58","1547a783")):
    instruction(s,off,code)
print(json.dumps({
 "wifi_queue":{"count":200,"item_bytes":8,"payload_bytes":1600,"handle_offset":0,"storage_offset_rv32":4},
 "task":{"function":"ppTask","priority_expression":"_task_get_max_priority()-2","create_pinned_offset":144,"delete_offset":152,"max_priority_offset":168},
 "conditional_nvs":{"menuconfig_offset":36,"nvs_open_offset":292,"unqualified":True},
 "logging_offsets":[332,336,340],
 "s31_independent_modem_clock":True,"s31_independent_calibration_clock":True,
 "s31_software_pd_macro_present":False,
 "execution_allowed":False,
 "limitations":"Exact instructions and source only. No indirect/ROM reachability proof, task lifecycle implementation, power ownership or ISR qualification."
},indent=2,sort_keys=True))
print("S31_WIFI_FIRST_TASK_PATH_PASS")
