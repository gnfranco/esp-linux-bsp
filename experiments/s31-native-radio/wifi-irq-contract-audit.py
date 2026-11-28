#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Pinned IRQ ownership/callsite gate; does not authorize hardware access."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess as sp
import tempfile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("runtime", type=Path)
p.add_argument("idf", type=Path, help="directory with verified IDF adapter files")
p.add_argument("interrupts", type=Path, help="directory with pinned interrupts.h")
p.add_argument("kernel", type=Path)
p.add_argument("cross_prefix")
a = p.parse_args()

def require(ok, why):
    if not ok:
        raise ValueError(why)

def blob(path, digest):
    b = path.read_bytes()
    require(hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest() == digest,
            "unexpected blob: " + str(path))
    return b.decode()

require(hashlib.sha256(a.runtime.read_bytes()).hexdigest() ==
        "1a3a30b511390c1618dbff01cb147ac8e9fc11185230665e7c49240836658fac", "runtime")
adapter = blob(a.idf/"components/esp_wifi/esp32s31/esp_adapter.c",
               "48b2ba9dc31037f74b22917664423321a16af8d2")
coex = blob(a.idf/"components/esp_coex/esp32s31/esp_coex_adapter.c",
            "ec8eddb75cdb0ef645fbb456e1ad8dec1a7b1555")
blob(a.idf/"wifi_os_adapter.h", "0495a83c5c2a28516e4997a69b9f596de9a86a0c")
blob(a.interrupts/"interrupts.h", "c0ac0a32cb05e9bd0e4b34fdfc3dd3d279f44a90")
blob(a.interrupts/"interrupts.c", "f7270cb3d2f10012fc931c5e2088b5fff98c778b")
matrix = blob(a.kernel/"drivers/irqchip/irq-esp-intmtx.c",
              "2417fe03d3499845c72700c9b6ce8c49b9b25d5d")
clic = blob(a.kernel/"drivers/irqchip/irq-esp-clic.c",
            "fd72d13eedad1d5c6d79b38cd6489d66c21736c5")
dts = blob(a.kernel/"arch/riscv/boot/dts/espressif/esp32s31.dtsi",
           "a323d1d3ee1006968420cda6e0a18c4019862d27")
for src, patterns in [
    (adapter, ["esp_rom_route_intr_matrix(cpu_no, intr_source, intr_num)",
               "esprv_int_set_priority(intr_num, intr_prio)",
               "esprv_int_set_type(intr_num, INTR_TYPE_LEVEL)",
               "intr_handler_set(n, (intr_handler_t)f, arg)",
               "esprv_int_enable(intr_mask)", "esprv_int_disable(intr_mask)",
               "return !xPortCanYield()"]),
    (coex, ["MALLOC_CAP_8BIT|MALLOC_CAP_INTERNAL",
            "portMUX_INITIALIZER_UNLOCKED", "portENTER_CRITICAL_ISR(wifi_int_mux)",
            "portENTER_CRITICAL(wifi_int_mux)", "portEXIT_CRITICAL_ISR(wifi_int_mux)",
            "portEXIT_CRITICAL(wifi_int_mux)"]),
    (matrix, ["#define INTMTX_MAX_SRC", "127U", "CLIC_SLOT_FIRST", "16U",
              "CLIC_SLOT_LAST", "47U", "priv->src_to_slot[src]",
              "irq_domain_alloc_irqs_parent", "raw_spin_lock_irqsave",
              "irq_chip_set_affinity_parent", "handle_level_irq"]),
    (clic, ["type != IRQ_TYPE_LEVEL_HIGH", "esp_clic_set_ie", "handle_level_irq",
            "generic_handle_domain_irq"]),
    (dts, ["interrupt-controller@10a00000", "interrupt-controller@20585000",
           "interrupt-parent = <&clic>"]),
]:
    for pattern in patterns:
        require(pattern in src, "missing source evidence: " + pattern)

# Compile the actual pinned hardware enum instead of hand-counting it.
ids = {"MAC": 120, "MAC_NMI": 121, "PWR": 122, "BB": 123, "COEX": 128}
with tempfile.TemporaryDirectory() as tmp:
    c = Path(tmp)/"irq.c"
    c.write_text('#include "interrupts.h"\n' +
        "".join(f'_Static_assert(ETS_MODEM_WIFI_{k}_INTR_SOURCE=={v},"{k}");\n'
                for k,v in ids.items() if k != "COEX") +
        '_Static_assert(ETS_MODEM_COEX_INTR_SOURCE==128,"COEX");\n'
        '_Static_assert(ETS_MAX_INTR_SOURCE==169,"count");\n')
    sp.run([a.cross_prefix+"gcc", "-march=rv32imafc", "-mabi=ilp32f",
            "-I"+str(a.interrupts.resolve()), "-fsyntax-only", str(c)], check=True)

def dis(section, function):
    s = sp.check_output([a.cross_prefix+"objdump", "-dr", "--section="+section,
                         str(a.runtime)], text=True)
    require(f"00000000 <{function}>:" in s, "function "+function)
    return s
def ins(s, off, op):
    require(re.search(r"(?m)^\s*"+off+r":\s+"+op+r"\s", s), "instruction "+off+" "+op)
def rel(s, off, kind, symbol):
    require(re.search(r"(?m)^\s*"+off+r":\s+R_RISCV_"+kind+r"\s+"+
                      re.escape(symbol)+r"\s*$", s), "relocation "+off+" "+symbol)

s = dis(".text.ic_set_interrupt_handler", "ic_set_interrupt_handler")
rel(s,"c","CALL","hal_init")
for off, op in (("20","58c8"),("22","479c"),("24","4685"),("26","4605"),
                ("28","07a00593"),("2c","9782"),("32","58c8"),("34","4685"),
                ("36","479c"),("38","4605"),("3a","07800593"),("3e","9782"),
                ("48","4505"),("4a","4b9c"),("4c","4601"),("52","9782"),
                ("5e","4bdc"),("60","4509"),("64","8782")):
    ins(s,off,op)
rel(s,"44","HI20","wDev_ProcessFiq")
rel(s,"4e","LO12_I","wDev_ProcessFiq")
s = dis(".text.ic_clear_interrupt_handler","ic_clear_interrupt_handler")
for off,op in (("e","4509"),("10","4f9c"),("12","9782"),("18","4601"),
               ("1a","4581"),("1c","4b9c"),("1e","4505"),("20","9782"),
               ("28","07800513"),("2c","47dc"),("2e","9782"),
               ("36","07a00513"),("3a","47dc"),("3c","9782")):
    ins(s,off,op)
rel(s,"44","CALL","hal_deinit")
s = dis(".text.wifi_hw_start","wifi_hw_start")
rel(s,"ea","CALL","ic_set_interrupt_handler")
rel(s,"f2","CALL","chip_enable")
s = dis(".text.wifi_hw_stop","wifi_hw_stop")
rel(s,"102","CALL","ic_mac_deinit")
rel(s,"10a","CALL","ic_clear_interrupt_handler")

s = dis(".text.wifi_init_in_caller_task","wifi_init_in_caller_task")
rel(s,"8","LO12_I","g_intr_lock_mux")
ins(s,"50","539c"); ins(s,"52","9782")
rel(s,"54","LO12_S","g_intr_lock_mux")
rel(s,"8c","CALL","ic_create_wifi_task")
s = dis(".text.wifi_deinit_in_caller_task","wifi_deinit_in_caller_task")
rel(s,"22","LO12_I","g_intr_lock_mux")
ins(s,"30","53dc"); ins(s,"32","9782")
rel(s,"34","LO12_S","g_intr_lock_mux")
s = dis(".wifi0iram.7","ppTask")
rel(s,"7a","LO12_I","g_intr_lock_mux")
ins(s,"7e","579c"); ins(s,"80","9782"); ins(s,"84","85aa")
rel(s,"86","LO12_I","g_intr_lock_mux")
ins(s,"9e","57dc"); ins(s,"a0","9782")
s = dis(".iram1.48","wDev_ProcessFiq")
for off,sym in (("3a","hal_mac_is_dma_enable"),("44","hal_mac_interrupt_get_event"),
                ("4e","hal_mac_interrupt_get_bsscolor"),("58","hal_pwr_interrupt_get_event"),
                ("62","pwr_hal_get_intr_raw_signal"),("7c","hal_mac_interrupt_clr_event"),
                ("84","hal_mac_interrupt_clr_bsscolor"),("a8","hal_pwr_interrupt_clr_event"),
                ("b2","hal_pwr_interrupt_clr_event"),("142","pp_post"),
                ("14c","lmacProcessRxSucData"),("15a","lmacPostTxComplete")):
    rel(s,off,"CALL",sym)
print(json.dumps({
    "wifi_irq_group": {"source_ids":[ids["MAC"],ids["PWR"]],"idf_logical_irq":1,
                       "idf_mask":2,"idf_priority":1,"handler":"wDev_ProcessFiq",
                       "linux_slot_policy":"distinct dynamic slots; serialized logical group"},
    "linux_matrix_max":127, "coex_source":ids["COEX"], "hardware_enum_count":169,
    "isr_peripheral_ack_observed":True,
    "limitations":"Static exact source/ELF checks; no complete reachable ISR/ROM graph, no latency or level deassertion proof, no IRQ registration or hardware access.",
    "execution_allowed":False
},indent=2,sort_keys=True))
print("S31_WIFI_IRQ_CONTRACT_STATIC_PASS")
