# S31 independent PREPARED owner PM admission retest (2026-11-29 UTC)

Continuation of NATIVE-WIFI-PREPARED-OWNER-20261129.md.
Exact kernel b442ec1fd6b837520ed7db5d623f5fdd93f15471 (including
the mutex-protected PM notifier registration), same owner DTB.

Candidate xipImage SHA256
0d8ae041881525ce19d137e0f4183e0242fe3c10456e28199242e2131e8dcb6b
(4323084 bytes), DTB
861e5277c1df001d8a0f675984572037639dcdbb49bb51f431c6f0b1f9cda6ed
(11633 bytes), BSDIFF from previous tested owner image
a85fd00556b8973326937ef487859f88488075f777fb7bbe10067596b543cde7.
Five original flash slots and both exact erase spans verified
before write; candidate verified. Both HP harts online, RV32,
CramFS RO, eth0 present. Staged clocks held 50ms, restored calls=0,
57 SAR checks. Two IRQ actions and five MMIO claims observed.
Userspace confirmed freeze is supported and requested it through
/sys/power/state. Request returned nonzero; dmesg recorded s2idle
entry and exit; boot ID remained unchanged; owner remained bound.
S31_OWNER_PM_VETO_PASS. Clean unbind removed all claims and owner.
Runtime rebind rejected. S31_PREPARED_OWNER_PASS; no screened kernel faults.
The test exercises the notifier veto, not an injected concurrent
boot-time sleep race.

Original exact spans and five flash slots restored and verified;
runtime verified after explicit reset. UART_FREE, FINAL_STATUS=0.
Private evidence on Orion s31-prepared-owner-pm-20261129 and
linvora-dev prepared-owner-pm-02/evidence-summary.
Archive SHA256:
079d7d5693698bbba3b9764b36b66f3178920bcc5e693a9bc2ef2c2486aa29fa.
All manifest entries verified after transfer.
No PHY, analog transaction, RF calibration, or persistent clock hold.

## Next gate

Current bench still has CONFIG_DEVMEM=y and STRICT_DEVMEM=n.
The resource reservation is not exclusive against raw privileged
userspace mappings. For a no-vendor runtime hold, require a
separate restricted config and proof of no competing access from
LP firmware, analog/SAR users, and other providers. A read-only
runtime audit is a preparatory step, not a radio grant.
