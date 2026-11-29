# S31 independent PREPARED resource owner (2026-11-29 UTC)

Continuation of NATIVE-WIFI-PREPARED-SESSION-20261129.md.
Kernel b442ec1fd6b837520ed7db5d623f5fdd93f15471 on
experiment/s31-native-wifi-irq-broker.

## Scope

New opt-in esp,modem-prepared-owner-bench on the existing staged
PREPARED boot-only bench. Require built-in broker, modules disabled,
static OF, SYSTEM_SCHEDULING and original bench prerequisites.
A driverless root device owns a devres group containing masked IRQ
actions, five MMIO region claims, the modem regmaps and an independently
allocated backend/session/journal. Callback data do not point to the
probe stack or platform binding. The static syscon/early IRQ providers
are assumed permanent; this is not a general hotplug or firmware grant.
ROM observation, when requested, precedes the staged writes.
Clean pre-write refusal or verified IDLE allows disposal; any incomplete
journal, live grant/handle, non-IDLE lease or global uncertainty blocks
disposal and retains claims/context until reboot. Serialize probe and
remove; a clean detach releases the group and root device, while
quarantine rejects reprobe. No userspace acquisition, vendor activation,
runtime clock hold, analog transaction or RF execution.

The root owner registers a PM notifier rejecting suspend/hibernate/
restore while bound or quarantined. Codex CLI 0.172.0 gpt-6.2-astra medium
read-only review exited successfully and identified a race with a sleep
transition already past PREPARE. Supervisor added nonblocking acquisition
of system_transition_mutex around notifier registration, confined to
the built-in PM_SLEEP case. A busy transition now refuses the probe
before root allocation or radio writes. The final image was rebuilt
after this fix; this exact revision has not yet been flashed.

## Validation

All three offline selftests passed normally and with ASan/UBSan.
35 write failures plus 35 drift failures through the journal and
again through the session API passed; additionally check disposable
predicate for IDLE, live grant, incomplete journal and quarantine.
Strict checkpatch zero errors/warnings/checks; git diff --check clean.
Incremental xipImage/dtbs builds passed before and after the PM fix.
Final xipImage SHA256:
0d8ae041881525ce19d137e0f4183e0242fe3c10456e28199242e2131e8dcb6b.

## Physical bench (before final PM race fix)

Candidate kernel SHA256
4b2e3655ca056ab8d992efdbf500ac311fc118494e270e7db72cbb52f409c1ad
(4323084 bytes); DTB SHA256
861e5277c1df001d8a0f675984572037639dcdbb49bb51f431c6f0b1f9cda6ed
(11633 bytes). Delta from previous tested image SHA256
1f84d6ca447427f2ffa9ad29a3d07c6d4dd795d8209367e7ad0f07a2480f9217.
Five original flash slots and both exact erase spans verified before
writing. Candidate verified. Same boot ID, both harts, eth0 present,
CLK0/CLK1 held for 50ms then restored with calls=0 and 57 SAR checks.
Root owner bound, two IRQ actions and five MMIO reservations observed
in /proc/interrupts and /proc/iomem in userspace.
Clean sysfs unbind removed both IRQ actions, all five MMIO claims
and root device. Runtime rebind rejected. No screened kernel faults.
S31_PREPARED_OWNER_PASS, candidate rc0. The inherited bench wrapper's
CANDIDATE_PHY_PREPARED_AND_PARAM_PASS label is historical; no new
parameter-copy test was performed.
Original exact two spans and five slots restored and verified; original
runtime confirmed by explicit reset. UART_FREE, FINAL_STATUS=0.
No physical quarantine injection, actual suspend attempt or persistent
clock hold tested. The final PM race fix was compile-tested only.

Private evidence on Orion s31-prepared-owner-20261129 and replicated
on linvora-dev prepared-owner-01/evidence-summary with manifest verified.
Archive SHA256:
a677e1cb7e1588660abc5eec0547f072607f6bee5026d4a5e860d9d6a79ce23e.
Build logs and Codex review in prepared-owner-01.

## Next gate

Retest final PM admission revision on board. Establish the no-vendor
exclusive runtime grant (including firmware, SAR and analog ownership)
and independent quiescence through release; separate boot-only admission
from runtime verification. Then add a distinct, default-off physical
PREPARED hold across userspace; verify across independent process
lifetimes and release or quarantine. No vendor PHY or RF call until the
actual analog-controller ownership and safe RF shutdown contract exist.
