# D94-A — Q3 policy audit (2026-12-11)

Baselines: kernel 4b228520d36fe2e0c910b706dbed21b6642dc5f7,
BSP 64a86222592b83d5e989285ac3987860ae612156.
Codex read-only audit completed rc=0; no kernel/BSP edits or flash.
D91-B reference q3 201040e4 POST_RX=0003c000 versus qualified native
D67 q3 final=0003e440. XOR 00002440: bits 6, 10, 13.
D82 receiving ELF and ECO0 ROM hashes reverified.

hal_init at 40045988-bc clears these bits across four contexts.
hal_mac_rx_set_policy rejects q>2 and modifies bits 6/10 alongside
other response-related registers for q0-2. hal_sniffer_enable and
disable preserve these three bits. No known bit-specific q3 TX
consumer was identified; exact field semantics remain unknown.
ECO0 save/restore bank includes q3, but pinned ELF callbacks are stubs.
No public field definitions found in pinned headers.

Decision: NO-GO for RX-enabled q3 delta with existing TX-isolation
evidence. D64 11-word inventory and D67 proposed-state guards
qualify sampled configuration, PA/PBUS masks, TX force-off and
clock restrictions, not transient autonomous response requests or
RF output. Require authoritative field/interlock evidence covering
ACK/Block ACK/trigger responses, or separately authorized shielded
A/B with positive-controlled TX request/event observer, calibrated
RF capture, and verified DUT reception of response-eligible traffic.
Disabled-CTRL set/restore would qualify only reversibility.

D94-B instead combines D92 format low-byte and D93 beacon-reload
edges, both separately physical PASS. No policy change. New explicit
DT gate esp,phy-mac-rx-format-reload-d94 requires D90-C chain and
rejects individual D92/D93 gates. Old profiles unchanged.
Test combined ordering, exact CTRL and format endpoints, failure
pinning and no replay, parsers, optimized and sanitized regression,
then build and physically qualify under the existing rollback
contract. No physical result claimed yet.

Private audit.log SHA256: cdce4da1edf0e770452db580425c41072d6d60e7a0d764684b21cbbb2a57cf9a
