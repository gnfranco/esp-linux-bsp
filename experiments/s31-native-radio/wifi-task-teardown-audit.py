#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Pinned static teardown callsite check. Never authorizes vendor execution."""
import argparse
import hashlib
import re
import subprocess
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("runtime", type=Path)
p.add_argument("cross_prefix")
a = p.parse_args()
if hashlib.sha256(a.runtime.read_bytes()).hexdigest() != "1a3a30b511390c1618dbff01cb147ac8e9fc11185230665e7c49240836658fac":
    raise SystemExit("unexpected runtime hash")

def dis(section, function):
    text = subprocess.check_output([a.cross_prefix + "objdump", "-dr", "--section=" + section, str(a.runtime)], text=True)
    if f"00000000 <{function}>:" not in text:
        raise SystemExit("unexpected symbol: " + function)
    return text

def ins(text, address, opcode):
    if not re.search(r"(?m)^\s*" + address + r":\s+" + opcode + r"\s", text):
        raise SystemExit("missing instruction " + address + " " + opcode)

def rel(text, address, kind, symbol):
    if not re.search(r"(?m)^\s*" + address + r":\s+R_RISCV_" + kind + r"\s+" + re.escape(symbol) + r"\s*$", text):
        raise SystemExit("missing relocation " + address + " " + symbol)

normal = dis(".text.pp_delete_task", "pp_delete_task")
rel(normal, "3e", "CALL", "pp_delete_task_manually")
rel(normal, "4a", "CALL", "pp_post")
rel(normal, "54", "CALL", "pp_delete_task_manually")
ins(normal, "8c", "55fd")  # timeout = -1
ins(normal, "8e", "5fdc")  # semaphore take at OSI offset 60
manual = dis(".text.pp_delete_task_manually", "pp_delete_task_manually")
rel(manual, "8", "LO12_I", "pp_task_hdl")
ins(manual, "18", "0987a783")  # _task_delete, offset 152
ins(manual, "1c", "9782")
rel(manual, "1e", "LO12_S", "pp_task_hdl")
rel(manual, "26", "LO12_I", "s_wifi_queue")
ins(manual, "34", "17c7a783")  # _wifi_delete_queue, offset 380
ins(manual, "38", "9782")
worker = dis(".wifi0iram.7", "ppTask")
rel(worker, "da", "LO12_I", "s_pp_task_del_sem")
ins(worker, "e4", "43bc")  # give before freeing the queue
rel(worker, "f0", "LO12_I", "s_wifi_queue")
ins(worker, "f4", "17c7a783")
rel(worker, "fe", "LO12_S", "pp_task_hdl")
rel(worker, "106", "LO12_S", "s_wifi_queue")
ins(worker, "10a", "4501")  # NULL handle
ins(worker, "10c", "0987a783")
ins(worker, "110", "9782")
print("normal: semaphore give precedes worker queue cleanup and self-delete")
print("fallback: remote task delete precedes queue cleanup; requires quiescence or fail-stop")
print("execution_allowed=false")
print("S31_WIFI_TASK_TEARDOWN_STATIC_PASS")
