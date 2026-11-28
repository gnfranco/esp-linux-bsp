# S31 Wi-Fi shared SAR state across baseband clock lease (2026-11-28)

Continuation of NATIVE-WIFI-BB-RESET-20261128.md.
Kernel experiment/s31-native-wifi-irq-broker
f122c8d48e4cf0b68b367fdeae38d3ab7e060d3c.

## Additional source qualification

Four official ESP-IDF sources at fff9895c82d744c7237be8847347bdd1b07c6643
verified against Git blob and SHA256: clk_gate_ll.h, lp_clkrst_reg.h,
lp_peri_clkrst_reg.h and adc_periph.c. Private
phy-adc-clocks-10/sources.tsv SHA256
52017f3a434595bc7e4a13a94dda303f99defc4a032fbb53c4eec6d1853bcc77.
Verified LP_PERICLKRST ADC_CTRL 0x20 clock gate bit30, reset bit31;
LP_AONCLKRST ANAPERI 0x18 reset bit31.
Existing pinned PMU POWER_PD_LPPERI_CNTL 0x138 uses force
policy bits 0 reset, 1 isolate, 2 PU, 3 no reset, 4 no iso, 5 PD.
LP AON DATE 0x02507300, LP PERI DATE 0x02509110, ADC DATE
0x02508220 (low 31 bits). ADC_LL uses LP ADC source/divider
and ADC DATE bit31 for clock enable. ADC trigger bits are WT,
not evidence of an inactive conversion. CTRL0/1 force bits27:26
and continuous bit25, CTRL2 timer bit24, threshold global enable
bit27, DMA transfer bit31, interrupt enable/raw, reference config,
and RO sample data are observed. No trigger or interrupt clear.
SAR force0 is FSM policy, not proof of power down or quiescence.

## Driver diagnostic

Opt-in esp,modem-sar-snapshot requires previous BB bench,
uses existing LP AON syscon phandle (validate compatible/range)
and exact named devm resources LP_PERI_CLKRST 0x20710000/0x400,
ADC 0x20815000/0x400. Requires PMU LP peri force 0x1c, identity,
LP ADC gate on/reset off and ANAPERI reset off. Rejects unknown
baseline rather than enabling access. Reads ADC DATE then selected
registers twice, checks LP policy again. Capture before ICG/PLL/BB,
while full BB gates held, and after complete restoration, compare
whole sampled words. Snapshot only: not continuous monitoring,
not independent physical quiescence or ownership proof.
No ADC/FE/analog I2C register writes; prior validated BB test is
repeated. No calibration or vendor execution.
First build had two format warnings on u32 mask results;
explicit unsigned int casts and added second AON reset check.
Final full build status 0, no warning/error lines, checkpatch 0/0.

## Build artifacts

Private wifi-sar-bench-01. XIP 4314892 bytes SHA256
2c300773d7fe495c27fb2d1c470c4ace4e1fa1d06091acde8e33edc982986588.
DTB 11421 bytes SHA256
e42f121cdd8547cabaf4a470bddd909276c82063341c29de06510f8c8b2d9d26.
Delta against previous BB image 66550 bytes SHA256
4a2bc601d87612347d63e9055bb2f97fa3b1f5905b9c4512dd30a611a41ebceb.
Reconstruction verified on Orion. DT diff only new resources
and opt-in properties, common DT remains disabled. Existing exact
backup spans DTB 12288 and XIP 4317184 bytes cover candidate.

## Physical result

Original flash verified before write, candidate verified. LP force
0x1c, AON date 0x02507300, analog reset 0, LP PERI date 0x02509110,
LP ADC_CTRL 0x40000004, ADC DATE 0x02508220. Across baseline,
BB-held (CLK_CONF1=0x5ff), restored: CTRL0/1 0x0003c000,
CTRL2 0x0000a000, threshold 0, INT_ENA 0, INT_RAW 0,
DMA_CONF 0x000000ff, REF_CONTROL 0, DATA_STATUS 0/0.
All words sampled twice per phase and matched exactly, no observed
conversion events, continuous mode/timer/DMA disabled; force 0/0
means FSM, not forced off. One boot, one BB gate transaction.
S31_WIFI_SAR_BENCH_PASS, candidate status 0, zero screened faults,
physical radio IRQs masked and idle counts zero. Both harts/eth0
present, USB device list observed (not data-transfer regression).
Exact two erase spans and all five original slots verified after
rollback; original runtime confirmed by explicit reset, UART free,
FINAL_STATUS=0. No FE gates written in this image.
Evidence archive 22296 bytes SHA256
 d6e572286d1987e1690ead3dc3df0b66c46705f288ad235fdc1cddcc98279cb2
replicated and manifest-verified in private wifi-sar-bench-01.
Raw UART retained on Orion s31-wifi-sar-bench-20261128:
candidate 52689 bytes SHA256
b5a9c3e82b9e42e71e3072422ccbae14abfe2ced5c25afa92d529b7732daa318;
restored 25771 bytes SHA256
66f9243e1be652aa8138f8a38eaa2859d7000abe2ab08e89ef871a9d6032d63f.
Offline wifi-sar-clock-audit.py passed 4-source integrity/semantic
checks, private sar-clock-audit.log SHA256
bfff9db19e812ec41303a421074fb8330864589d157a80160ef1c579ffb5300c.
No vendor code or raw UART published; no upstream PR.
