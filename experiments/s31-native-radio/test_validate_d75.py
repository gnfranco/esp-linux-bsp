#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Synthetic positive and negative witnesses; no RF or RX claims."""
import unittest
from test_validate_d73 import trace as d73_trace, base
from validate_d75 import validate

ID = "v=1 generation=1 attempt=1 "

def trace(low=0, reserve=False):
    rows = [r for r in d73_trace() if "phase=POST" not in r]
    def edge(p, a, beg, store, end, old, bef, new, aft):
        return (f"S31_D75_EDGE {ID}phase={p} addr={a} begin={beg} store={store} end={end} "
                f"before={old:08x}/{old:08x} before_at={bef} after={new:08x}/{new:08x} after_at={aft} verified=1")
    bb = ("before=00000000/00000000 before_at=0 after=00000000/00000000 after_at=0" if reserve else
          "before=00000002/00000002 before_at=210500010 after=00000002/00000002 after_at=210500090")
    records = [
        edge("SET", "20109c18", 2250000, 2300000, 2350000, 0, 2250010, 2, 2310000),
        f"S31_D75_ENABLE {ID}addr=20104080 store=2499990 pair=8005b000/8005b000 pair_at=2500010",
        edge("DISABLE", "20104080", 210900000, 210900100, 211000000, 0x8005b000, 210900010, 0x5b000, 210900200),
        edge("RESTORE", "20109c18", 211010000, 211020000, 211100000, 2, 211010100, 0, 211030000),
        f"S31_D75_MPDU_BB {ID}addr=20109c18 {bb}",
        f"S31_D75_RESULT {ID}outcome=diagnostic-pass stage=complete first_failure=none mpdu_valid={int(not reserve)} "
        "rx=unvalidated bad_pair=00000000/00000000 bad_at=0 window_begin=100 deadline=3000000000 "
        "inverse_cutoff=710900000 lease_deadline_ms=4000 d73_inverse=211200100 d72_inverse=211500100 "
        "d71_inverse=212000100 fe_inverse=213000000 reset_required=1",
    ]
    n = next(i for i, row in enumerate(rows) if row.startswith("S31_MAC_RX_WINDOW outcome=")) + 1
    rows[n:n] = records
    read = int(not reserve)
    i = next(i for i, row in enumerate(rows) if row.startswith("S31_D71_PAIR ") and "phase=PRE " in row) + 1
    rows.insert(i, f"S31_D75_MPDU {ID}phase=POST_WINDOW addr=2010430c begin=210500000 end={210500100 if read else 0} "
                f"cutoff=335500000 attempted=1 read={read} valid={read} word={low:08x} low16={low:04x} "
                f"local_ns=2789500000 session_ms={3000 if read else 1625} pre_guard={read} post_guard={read} reason={'ok' if read else 'reserve'}")
    return rows

class D75Test(unittest.TestCase):
    def test_valid(self):
        for low, reserve, state in ((0,False,"ZERO"),(2,False,"NONZERO"),(0,True,"UNAVAILABLE")):
            with self.subTest(state=state):
                self.assertEqual(validate("\n".join(trace(low,reserve)),base)[1:],(state,None if reserve else low,"no-frame-evidence"))

    def test_record_defects(self):
        rows=trace()
        for i,row in enumerate(rows):
            if row.startswith("S31_D75_"):
                for repl in ([],[row,row],[row+" extra"]):
                    with self.subTest(row=row,repl=repl):
                        with self.assertRaises(RuntimeError):
                            validate("\n".join(rows[:i]+repl+rows[i+1:]),base)

    def test_bad_values_and_chronology(self):
        log="\n".join(trace())
        for old,new in (("after=00000002/00000002","after=00000003/00000003"),
                        ("pair=8005b000/8005b000","pair=8005b001/8005b001"),
                        ("generation=1 attempt=1 phase=DISABLE","generation=2 attempt=1 phase=DISABLE"),
                        ("inverse_cutoff=710900000","inverse_cutoff=710900001"),
                        ("d72_inverse=211500100","d72_inverse=211500101"),
                        ("deadline=3000000000","deadline=5000000000"),
                        ("local_us=3000000","local_us=2676000"),
                        ("local_ns=2789500000","local_ns=2789500001"),
                        ("session_ms=3000","session_ms=1625"),
                        ("post_guard=1","post_guard=0"),
                        ("cutoff=335500000","cutoff=335500001")):
            with self.subTest(old=old):
                self.assertIn(old,log)
                with self.assertRaises(RuntimeError):
                    validate(log.replace(old,new,1),base)
        with self.assertRaises(RuntimeError):
            validate("\n".join(trace(reserve=True)).replace("session_ms=1625","session_ms=3000"),base)

if __name__=="__main__":
    unittest.main()
