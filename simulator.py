"""Simulador educativo OHLC, sem acesso a corretoras ou ordens reais.

Execucao conservadora: gaps de posicoes antigas na abertura; novas entradas na
abertura; stops intradiarios; saidas por horizonte apenas no fecho. As vendas
no fecho nao financiam compras retroativas na abertura.
"""
from copy import deepcopy
from datetime import date
from math import floor, isfinite

SLIPPAGE = 0.001
MAX_POSITION = 0.20
MAX_RISK = 0.01
MAX_POSITIONS = 5
HOLD_LIMIT = {'A': 5, 'B': 15, 'C': 40}


def _date(value):
    return date.fromisoformat(value)


def _sell(s, ledger, key, day, raw_price, reason):
    pos = ledger['positions'].pop(key)
    price = raw_price * (1 - SLIPPAGE)
    proceeds = pos['qty'] * price
    s['capital'][pos['portfolio']] += proceeds
    ledger['trades'].append({
        'day': day, 'ticker': pos['ticker'], 'portfolio': pos['portfolio'],
        'entry_day': pos['entry_day'], 'qty': pos['qty'],
        'entry': pos['entry'], 'exit': round(price, 6),
        'pnl': round(proceeds - pos['cost'], 4), 'reason': reason
    })


def simulate_session(state, day, bars, activated_after):
    s = deepcopy(state)
