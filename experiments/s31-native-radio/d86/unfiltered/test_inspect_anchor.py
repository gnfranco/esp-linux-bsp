import unittest
from inspect_anchor import inspect
BEGIN=0x4000a1e4
END=BEGIN+20
def sync(pc, index=0):
    return bytes([8])+index.to_bytes(2,'little')+(((pc>>1)<<7)|0x73).to_bytes(5,'little')
def support(index=0,qual=0):
    return bytes([5])+index.to_bytes(2,'little')+(0x40f|(qual<<6)).to_bytes(2,'little')
class AnchorTests(unittest.TestCase):
    def test_sync_and_tail(self):
        a=inspect(bytes(14)+sync(BEGIN)+support(1)+bytes(5),BEGIN,END)
        self.assertIn('linked_window=1',a[1]); self.assertEqual(a[-1],'UNDECODED_ZERO_TAIL n=5')
    def test_no_scan(self):
        self.assertEqual(inspect(bytes(13)+sync(BEGIN),BEGIN,END),['NO_INITIAL_ANCHOR_BOUNDARY'])
        a=inspect(bytes(14)+b'\x01'+sync(BEGIN),BEGIN,END)
        self.assertEqual(len(a),2); self.assertTrue(a[-1].startswith('UNDECODED_FRAMING'))
    def test_loss_and_index(self):
        self.assertEqual(inspect(bytes(14)+support(0,2)+sync(BEGIN,1),BEGIN,END)[-1],'TRACE_LOSS')
        self.assertTrue(inspect(bytes(14)+sync(BEGIN,1),BEGIN,END)[-1].startswith('UNDECODED_INDEX'))
    def test_outside(self):
        self.assertIn('linked_window=0',inspect(bytes(14)+sync(END),BEGIN,END)[1])
