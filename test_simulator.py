import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from simulator import simulate_session

BASE={'capital':{'A':10000.,'B':10000.,'C':10000.},'signals':[{'session':'2026-12-07','portfolio':'A','ticker':'XYZ','stop_reference':95.,'status':'PENDENTE'}]}
def bar(o,h,l,c): return {'XYZ':{'open':o,'high':h,'low':l,'close':c}}
class SimulatorTests(unittest.TestCase):
    def test_no_retroactive(self):
        self.assertNotIn('simulation',simulate_session(BASE,'2026-12-07',bar(100,105,98,103),'2026-12-07'))
    def test_next_day_entry_and_risk(self):
        s=simulate_session(BASE,'2026-12-08',bar(100,105,98,103),'2026-12-06')
        p=s['simulation']['positions']['A:XYZ']
        self.assertEqual(p['qty'],19)
        self.assertLessEqual(p['qty']*(p['entry']-95),100)
        self.assertEqual(len(s['simulation']['orders']),1)
    def test_stop_on_entry_day(self):
        s=simulate_session(BASE,'2026-12-08',bar(100,103,94,97),'2026-12-06')
        self.assertEqual(len(s['simulation']['trades']),1)
        self.assertEqual(s['simulation']['trades'][0]['reason'],'STOP_ENTRADA')
        self.assertEqual(s['simulation']['positions'],{})
    def test_gap_stop(self):
        s=simulate_session(BASE,'2026-12-08',bar(100,105,98,103),'2026-12-06')
        t=simulate_session(s,'2026-12-09',bar(90,92,87,91),'2026-12-06')
        self.assertEqual(t['simulation']['trades'][0]['reason'],'STOP_GAP')
        self.assertEqual(t['simulation']['positions'],{})
    def test_repeated_session(self):
        s=simulate_session(BASE,'2026-12-08',bar(100,105,98,103),'2026-12-06')
        with self.assertRaises(ValueError): simulate_session(s,'2026-12-08',bar(100,105,98,103),'2026-12-06')
    def test_missing_bar_blocks(self):
        s=simulate_session(BASE,'2026-12-08',bar(100,105,98,103),'2026-12-06')
        with self.assertRaises(ValueError): simulate_session(s,'2026-12-09',{},'2026-12-06')
if __name__=='__main__': unittest.main()
