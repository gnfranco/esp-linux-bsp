# Native digital ADC qualification — 2026-11-30

Linux fe93a2cca19d51759f2d61b229a7c31472130a28. Builds on NATIVE-WIFI-POWERED-BBPLL-REG4-20261130.md. Default-off esp,phy-adc-digital-trial requires the powered reg4 profile and a fixed kernel without DEVMEM, IIO, MODULES, OF_OVERLAY, REMOTEPROC. Existing resource claim, LP disable, PAU reset and exact SAR snapshots checked through the runtime grant. This is a fixed bench ownership condition, not proof of universal hardware exclusion.

After fresh powered reg4 reads and selector/route restore, require bits3:2 zero. Four exact FE+0x448 writes: 16100000 -> 16100002 -> 16100003 -> 16100002 -> 16100000, each bracketed by full context verification and double readback. Separate fixed 100 ms forward/inverse windows (full context checks cost far more than MMIO), reserve 200 ms in new profile only; fixed 2300 ms session unchanged. No added analog slave write or other FE field write. Mask or time refusal before ADC stores skips the trial; uncertain stores quarantine, no replay. Pending until RF-off final health and ADC baseline recheck. This tests digital configuration, not ADC sample acquisition.

41 new host model cases and prior worker regression cases passed optimized/ASan/UBSan (LSan disabled due to sandbox). Strict checkpatch driver and model 0 errors/warnings/checks. Kernel build no warnings; DTB diff adds only property. Codex timed out after implementation, manually increased phase bound from 40 to 100 ms and reran models.

Orion s31-runtime-worker-adc-inverse-20261130: generation1 and2 each verified four stores with exact restore, powered and unpowered reg4 byte63. All physical regression markers, three dwell cycles 2443/2495/2486ms, full original flash digest and Linux runtime restored; UART free, FINAL_STATUS=0. No RX/TX or RFPLL lock claimed.

SHA256:
- XIP 4cac7235bca0e4357cda99d9abba1f61d88e484dd92bd0f47a90c418e098a64e
- DTB 00372d75fe1573df1723d070958f63036ee0184510ce491cd4e227f61f31115f
- candidate full c5fc7560db7e71cee11147a0fa78f713ff5394cb27865ef51f9841ab85d07660
- session 25b36342ba28d238986ae075c130fda433b0fb9a7723a1de4eb6d18c059bc300
- owner bb3e7c998827c1ddcad3daa9412b14736b4790dfac406b147da9954cb754d86a
- UART 911b2904e3af429460ec08540ad54303e9d09d212b2cc26fcdfae2617d702d6a
- restore 393dfd3f33dade5e89dcce5049a19efe94e330f27d57ddc98f77ef716d5d374c
- runtime 520b17e001f7a55d52c6eb864d5b3b91c3f809878fdeaaa3a17b63a37fd2290c

Next: audit vendor phy_i2cmst_reg_init at ANA+0x18, mask 0x600 to 0x400 already satisfied in powered 2900e408, then bit6 set to 2900e448. Determine exact field semantics and admissible inverse, including hardware-master exclusion gap, before a guarded combined ADC/master trial. Preserve previous profiles and do not infer RFPLL lock.
