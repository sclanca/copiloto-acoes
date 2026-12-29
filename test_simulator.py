import unittest
from simulator import simulate_session


def base(signals=None):
    return {'capital': {'A': 10000., 'B': 10000., 'C': 10000.},
            'signals': signals or []}


def signal(day='2026-12-07', ticker='XYZ', p='A', stop=95.):
    return {'session': day, 'portfolio': p, 'ticker': ticker,
            'stop_reference': stop, 'status': 'PENDENTE'}


def bars(o=100, h=105, l=98, c=103):
    return {'XYZ': {'open': o, 'high': h, 'low': l, 'close': c}}


class Tests(unittest.TestCase):
    def test_no_retroactive(self):
        self.assertNotIn('simulation', simulate_session(base([signal()]), '2026-12-07', bars(), '2026-12-07'))

    def test_next_day_entry_and_risk(self):
        s = simulate_session(base([signal()]), '2026-12-08', bars(), '2026-12-06')
        self.assertEqual(s['simulation']['positions']['A:XYZ']['qty'], 19)
        self.assertEqual(len(s['simulation']['orders']), 1)

    def test_stop_on_entry_day(self):
        s = simulate_session(base([signal()]), '2026-12-08', bars(100, 103, 94, 97), '2026-12-06')
        self.assertEqual(s['simulation']['trades'][0]['reason'], 'STOP_ENTRADA')
        self.assertFalse(s['simulation']['positions'])

    def test_gap_stop(self):
        s = simulate_session(base([signal()]), '2026-12-08', bars(), '2026-12-06')
        t = simulate_session(s, '2026-12-09', bars(90, 92, 87, 91), '2026-12-06')
        self.assertEqual(t['simulation']['trades'][0]['reason'], 'STOP_GAP')

    def test_repeated_session(self):
        s = simulate_session(base([signal()]), '2026-12-08', bars(), '2026-12-06')
        with self.assertRaises(ValueError):
            simulate_session(s, '2026-12-08', bars(), '2026-12-06')

    def test_missing_bar_blocks(self):
        s = simulate_session(base([signal()]), '2026-12-08', bars(), '2026-12-06')
        with self.assertRaises(ValueError):
            simulate_session(s, '2026-12-09', {}, '2026-12-06')

    def test_signal_expiry(self):
        s = simulate_session(base([signal('2026-12-09')]), '2026-12-16', bars(), '2026-12-08')
        self.assertEqual(s['signals'][0]['status'], 'EXPIRADO')
        self.assertFalse(s['simulation']['orders'])

    def test_no_close_proceeds_at_open(self):
        s = base([signal('2026-12-09', 'NEW', stop=90)])
        s['capital']['A'] = 0.
        s['simulation'] = {'last_day': '2026-12-09', 'positions': {
            'A:OLD': {'portfolio': 'A', 'ticker': 'OLD', 'entry_day': '2026-12-01',
                      'entry': 100., 'cost': 10000., 'qty': 100, 'stop': 50., 'held_sessions': 4}},
            'trades': [], 'orders': [], 'equity': []}
        b = {'OLD': {'open': 100, 'high': 110, 'low': 99, 'close': 110},
             'NEW': {'open': 100, 'high': 105, 'low': 98, 'close': 103}}
        t = simulate_session(s, '2026-12-10', b, '2026-12-08')
        self.assertEqual(t['simulation']['trades'][0]['reason'], 'HORIZONTE')
        self.assertEqual(len(t['simulation']['orders']), 0)

    def test_open_valuation_not_close(self):
        s = base([signal('2026-12-09', 'NEW', stop=90)])
        s['capital']['A'] = 1000.
        s['simulation'] = {'last_day': '2026-12-09', 'positions': {
            'A:OLD': {'portfolio': 'A', 'ticker': 'OLD', 'entry_day': '2026-12-09',
                      'entry': 100., 'cost': 9000., 'qty': 90, 'stop': 50., 'held_sessions': 0}},
            'trades': [], 'orders': [], 'equity': []}
        b = {'OLD': {'open': 100, 'high': 1000, 'low': 99, 'close': 1000},
             'NEW': {'open': 100, 'high': 105, 'low': 98, 'close': 103}}
        t = simulate_session(s, '2026-12-10', b, '2026-12-08')
        self.assertEqual(t['simulation']['positions']['A:NEW']['qty'], 9)

    def test_equity_reconciliation(self):
        s = simulate_session(base([signal()]), '2026-12-08', bars(), '2026-12-06')
        self.assertAlmostEqual(s['simulation']['equity'][-1]['A'],
            round(s['capital']['A'] + 19 * 103, 2))

    def test_invalid_nan(self):
        with self.assertRaises(ValueError):
            simulate_session(base(), '2026-12-08', bars(c=float('nan')), '2026-12-06')


if __name__ == '__main__':
    unittest.main()
