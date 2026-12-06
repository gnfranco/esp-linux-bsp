#!/usr/bin/env python3
"""Compare only a validated receiving D68-C IDF window to Linux D68."""
import importlib.util
import re
import sys
from pathlib import Path
p=Path(__file__).parent
spec=importlib.util.spec_from_file_location('v',p/'validate-reference.py')
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
linux=[int(x,16) for x in '5dc00000/ffff0000/91580002/ffffffff/ffffffff/ffff0000/c0000000/10201002/64646400/001be7ff/00000004/66660000/00780369/00200a61/2900e448/0000f7ff/00002004'.split('/')]
regs=[]
for line in (p/'reference-app/main/d68_vector.def').read_text().splitlines():
    m=re.match(r'D68_REG\((\d+), (.*), (0x[0-9a-f]{8})\)',line)
    if m: regs.append((int(m.group(1)),m.group(2),m.group(3)))
assert [x[0] for x in regs]==list(range(17))
text=Path(sys.argv[1]).read_text(errors='replace').replace('\r','')
v.validate(text)
fields={
    0: [(26,1,'XPD_MPLL_I2C'),(30,1,'XPD_MPLL')],
    2: [(26,1,'ANA_I2C_ISO'),(27,1,'ANA_I2C_RETENTION'),(28,1,'BB_I2C_POWER')],
    5: [(16,4,'PMU_PLL_POWER_STATE'),(20,4,'PMU_PLL_CLOCK_STATE')],
    6: [(30,1,'XPD_PERIF_I2C'),(31,1,'RSTB_PERIF_I2C')],
    7: [(28,1,'CLK_MODEM_SEC_APB_EN')],
    9: [(16,1,'CLK_BT_APB_EN'),(17,1,'CLK_BTBB_EN'),(20,1,'FE_ADC_EN'),(21,1,'FE_DAC_EN')],
    10:[(0,1,'CLK_WIFIPWR_EN'),(1,1,'CLK_COEX_EN'),(2,1,'CLK_I2C_MST_EN'),(3,1,'CLK_LP_TIMER_EN')],
    12:[(25,1,'ANA_CTRL_BUSY')],13:[(25,1,'ANA_CTRL_BUSY')]
}
print('phase\tregister\taddress\tlinux\tidf\txor\tchanged header fields')
for phase,_,_,_,_,_,raw in v.SNAP.findall(text):
    idf=[int(x,16) for x in raw.split('/')]
    for (i,symbol,addr),a,b in zip(regs,linux,idf):
        fs=[]
        for shift,width,name in fields.get(i,[]):
            mask=(1<<width)-1
            x=(a>>shift)&mask;y=(b>>shift)&mask
            if x!=y: fs.append(f'{name}[{shift+width-1}:{shift}] {x}->{y}')
        print(f'{phase}\t{symbol}\t{addr}\t{a:08x}\t{b:08x}\t{a^b:08x}\t'+(', '.join(fs) if fs else '-'))
print('NOTE: differences are observations, not causal proof. PMU PLL state is not RFPLL lock.')
