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
    if _date(day) <= _date(activated_after):
        return s
    ledger = s.setdefault('simulation', {
        'last_day': activated_after, 'positions': {}, 'trades': [],
        'orders': [], 'equity': []
    })
    if _date(day) <= _date(ledger['last_day']):
        raise ValueError('Sessao duplicada ou fora de ordem')
    for key in ledger['positions']:
        if ledger['positions'][key]['ticker'] not in bars:
            raise ValueError('OHLC em falta para posicao aberta: ' + key)
    for ticker, bar in bars.items():
        values = [bar.get(k) for k in ('open', 'high', 'low', 'close')]
        if any(not isinstance(v, (int, float)) or not isfinite(v) or v <= 0 for v in values):
            raise ValueError('OHLC invalido: ' + ticker)
        o, h, l, c = values
        if not (l <= min(o, c) <= max(o, c) <= h):
            raise ValueError('OHLC invalido: ' + ticker)

    # 1. Na abertura, liquidar gaps abaixo do stop; contar sessoes detidas.
    for key, pos in list(ledger['positions'].items()):
        pos['held_sessions'] += 1
        if bars[pos['ticker']]['open'] <= pos['stop']:
            _sell(s, ledger, key, day, bars[pos['ticker']]['open'], 'STOP_GAP')

    # 2. Expirar sinais antes de tentar novas entradas.
    for sig in s.get('signals', []):
        if sig.get('status') != 'PENDENTE' or not sig.get('session'):
            continue
        age = (_date(day) - _date(sig['session'])).days
        if _date(sig['session']) <= _date(activated_after) or age > 5:
            sig['status'] = 'EXPIRADO'
            sig['note'] = ('Sinal anterior a ativacao' if _date(sig['session']) <= _date(activated_after)
                           else 'Prazo de 5 dias ultrapassado')

    # 3. Comprar apenas com caixa e cotacoes de ABERTURA, sem olhar ao fecho.
    new_keys = set()
    for p in 'ABC':
        candidates = [sig for sig in s.get('signals', [])
                      if sig.get('portfolio') == p and sig.get('status') == 'PENDENTE'
                      and sig.get('session') and _date(activated_after) < _date(sig['session']) < _date(day)
                      and (_date(day) - _date(sig['session'])).days <= 5]
        candidates.sort(key=lambda x: (x['session'], x['ticker']), reverse=True)
        seen = set()
        for sig in candidates:
            ticker = sig['ticker']
            key = p + ':' + ticker
            if ticker in seen:
                sig['status'] = 'SUBSTITUIDO'
                continue
            seen.add(ticker)
            if key in ledger['positions'] or any(o['portfolio'] == p and o['ticker'] == ticker and o['day'] == day for o in ledger['orders']):
                sig['status'] = 'DUPLICADO'
                continue
            if sum(v['portfolio'] == p for v in ledger['positions'].values()) >= MAX_POSITIONS:
                sig['note'] = 'Aguardar: limite de posicoes atingido'
                continue
            if ticker not in bars:
                sig['note'] = 'Aguardar: dados OHLC indisponiveis'
                continue
            entry = bars[ticker]['open'] * (1 + SLIPPAGE)
            stop = sig.get('stop_reference')
            if not isinstance(stop, (int, float)) or not isfinite(stop) or stop <= 0 or stop >= entry:
                sig['status'] = 'REJEITADO_STOP'
                sig['note'] = 'Stop invalido para entrada'
                continue
            # Aberturas sao conhecidas no instante da entrada; fechamentos nao.
            equity_open = s['capital'][p] + sum(v['qty'] * bars[v['ticker']]['open']
                for v in ledger['positions'].values() if v['portfolio'] == p)
            qty = min(floor(equity_open * MAX_RISK / (entry - stop * (1 - SLIPPAGE))),
                      floor(equity_open * MAX_POSITION / entry),
                      floor(s['capital'][p] / entry))
            if qty < 1:
                sig['status'] = 'REJEITADO_RISCO'
                sig['note'] = 'Dimensao minima excede limites de risco'
                continue
            cost = qty * entry
            s['capital'][p] -= cost
            ledger['positions'][key] = {
                'portfolio': p, 'ticker': ticker, 'entry_day': day,
                'entry': round(entry, 6), 'cost': cost, 'qty': qty,
                'stop': stop, 'held_sessions': 0
            }
            new_keys.add(key)
            ledger['orders'].append({'day': day, 'portfolio': p, 'ticker': ticker,
                                     'qty': qty, 'price': round(entry, 6), 'status': 'SIMULADA'})
            sig['status'] = 'SIMULADO'

    # 4. Stops intradiarios (incluindo entradas novas). Nunca presumir fill sem derrapagem.
    for key, pos in list(ledger['positions'].items()):
        if bars[pos['ticker']]['low'] <= pos['stop']:
            _sell(s, ledger, key, day, pos['stop'],
                  'STOP_ENTRADA' if key in new_keys else 'STOP')

    # 5. Horizontes no FECHO. Proveitos nao financiam compras no mesmo open.
    for key, pos in list(ledger['positions'].items()):
        if pos['held_sessions'] >= HOLD_LIMIT[pos['portfolio']]:
            _sell(s, ledger, key, day, bars[pos['ticker']]['close'], 'HORIZONTE')

    ledger['last_day'] = day
    ledger['equity'].append({'day': day, **{
        p: round(s['capital'][p] + sum(v['qty'] * bars[v['ticker']]['close']
                    for v in ledger['positions'].values() if v['portfolio'] == p), 2)
        for p in 'ABC'
    }})
    return s
