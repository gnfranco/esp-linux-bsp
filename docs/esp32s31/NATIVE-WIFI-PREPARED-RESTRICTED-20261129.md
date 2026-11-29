# S31 restricted PREPARED owner physical qualification

Continuation of NATIVE-WIFI-RUNTIME-GRANT-AUDIT-20261129.md.
Exact kernel b1fee50230813c4ee000db2fa66318beeb50b7bd.
Restricted config SHA256
2e6a9d6fdd001cc49c4a8848389fad090fc6f6c4c916463d3231967fd4d0231f.
Full incremental xipImage/dtbs build exit 0, elapsed 1216.34s with
one CPU-equivalent quota. No original config or image discarded.
XIP 4232908 bytes SHA256
fe1fa7de4003c8c533444fc401ac7ea94bbc823c5b75c877030659308cb95720.
Previous owner DTB 11633 bytes SHA256
861e5277c1df001d8a0f675984572037639dcdbb49bb51f431c6f0b1f9cda6ed.
Delta from audit-tested image SHA256
ef042b562dc46c96b805c7108e5778374c06be8ed116135671dfddb5993a1e7c.
Exact image reconstructed on Orion, inside existing erase-span backup.

First candidate boot confirmed two HP harts, RV32 F-only ISA,
read-only CramFS, eth0 present and root user. /dev/mem absent:
a special shell builtin redirection error suppressed the test
harness's completion marker, so the first run timed out at command
level and returned candidate rc1. No kernel fault screened.
Automatic rollback verified both exact spans and five slots, reset
and original runtime, UART free. Preserve first attempt evidence;
do not count it as a pass.

Retest identical kernel and DTB using a child shell for the read-only
open check. Root /dev/mem open rejected; debugfs not present in
/proc/filesystems. S31_RESTRICTED_USER_ACCESS_PASS. Boot-only prepared
50ms dwell and restore calls=0. Five MMIO claims, two masked IRQ
actions, three identical runtime audit samples with devmem=0:
lp_pwr0=1ff00001 lp_wakeup=00000000 lp_ctrl=00000000
lp_waiti=1 lp_stall_ready=0 lp_force_stall=0 lp_clk_force=0.
PM freeze rejected, same boot ID; clean unbind and runtime rebind
refusal. Both harts online. No screened kernel faults. Retest
candidate rc0; exact two erase spans and all five original flash
slots restored and verified, explicit reset original runtime PASS,
UART_FREE, FINAL_STATUS=0. No new vendor call or persistent hold.

Reproducible audit against final.config and new physical owner.log:
17 pinned files PASS, restricted config PASS, runtime observation
PASS, LP exclusion and durable runtime grant NOT ESTABLISHED.
No claim of protection against all privileged kernel or firmware
agents; /dev/mem and debugfs restrictions close specific interfaces.

Orion private dirs s31-prepared-restricted-20261129 and
s31-prepared-restricted-retest-20261129; replicated summary and
all manifest entries verified at linvora-dev prepared-restricted-01.
Archive SHA256:
d3b31d60a7698a1f34207b133410a7795bf0f9dcf338659032acaf8bbbdcb9bc.
Build and offline audit logs retained there.
