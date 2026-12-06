#!/usr/bin/env python3
import time, pathlib, serial, re
raw=pathlib.Path('reference.uart')
s=serial.Serial(port=None, baudrate=115200, timeout=.2, exclusive=True)
s.port='/dev/ttyUSB0'
s.dtr=s.rts=False
with raw.open('wb',buffering=0) as out:
    try:
        s.open()
        s.dtr=False
        s.rts=True
        time.sleep(.1)
        s.rts=False
        deadline=time.monotonic()+30
        buf=b''
        while time.monotonic()<deadline:
            data=s.read(4096)
            if data:
                out.write(data)
                buf+=data
                if len(buf)>1_000_000: raise RuntimeError('UART output limit')
                if re.search(rb'D68C window_begin_us=.*\n',buf): break
        else: raise RuntimeError('reference result not received')
    finally: s.close()
