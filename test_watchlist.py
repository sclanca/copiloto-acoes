import unittest
import engine

class WatchlistTests(unittest.TestCase):
    def test_universe(self):
        self.assertEqual(len(engine.BASE_SYMS),15)
        self.assertEqual(len(engine.CARLYLE_WATCHLIST),9)
        self.assertEqual(len(engine.SYMS),23)
        self.assertEqual(len(engine.SYMS),len(set(engine.SYMS)))
    def test_original_universe_preserved(self):
        self.assertTrue(set(engine.BASE_SYMS).issubset(engine.SYMS))
        self.assertEqual(engine.SYMS.count('CRWV'),1)
    def test_watchlist_activation_after_history(self):
        self.assertGreater(engine.WATCHLIST_START, engine.ACTIVATION)
    def test_no_change_to_simulator_risk(self):
        import simulator
        self.assertEqual(simulator.MAX_RISK,0.01)
        self.assertEqual(simulator.MAX_POSITION,0.20)
        self.assertEqual(simulator.SLIPPAGE,0.001)
if __name__ == '__main__': unittest.main()
