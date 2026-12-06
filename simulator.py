"""Motor virtual experimental (nao ligado ao workflow). Sem ordens reais.

Processa UMA barra diaria fechada por chamada. Aberturas de posicoes apenas
para sinais de sessoes anteriores e posteriores a activated_after.
"""
from copy import deepcopy
from math import floor
from datetime import date
def day_from_iso(x): return date.fromisoformat(x)

SLIPPAGE = 0.001
MAX_POSITION = 0.20
MAX_RISK = 0.01
MAX_POSITIONS = 5
HOLD_LIMIT = {'A': 5, 'B': 15, 'C': 40}  # 40 sessoes = aproximacao a 8 semanas


def simulate_session(state, day, bars, activated_after):
    """Retorna estado novo; bars: ticker -> {open, high, low, close}.

    Sem dados de um ticker com posicao, a simulacao falha (nao marca lucro).
    Entradas no open da sessao seguinte; saidas em stop ou horizonte no close.
    Caso stop e abertura conflituem, abertura prevalece (gap adverso).
    """
    s = deepcopy(state)
    if day <= activated_after:
        return s
    ledger = s.setdefault('simulation', {'last_day': activated_after, 'positions': {}, 'trades': [], 'orders': [], 'equity': []})
    if day <= ledger['last_day']:
        raise ValueError('Sessao duplicada ou fora de ordem')
    for key in ledger['positions']:
        ticker = key.split(':', 1)[1]
        if ticker not in bars:
            raise ValueError('OHLC em falta para posicao aberta: ' + ticker)
    for ticker, bar in bars.items():
        if any(bar.get(k, 0) <= 0 for k in ('open', 'high', 'low', 'close')) or not (bar['low'] <= min(bar['open'], bar['close']) <= max(bar['open'], bar['close']) <= bar['high']):
            raise ValueError('OHLC invalido: ' + ticker)

    # Primeiro gerir stops das posicoes existentes, sem usar fecho para decidir entrada.
    for key, pos in list(ledger['positions'].items()):
        bar = bars[key.split(':', 1)[1]]
        pos['held_sessions'] += 1
        reason = None
        if bar['open'] <= pos['stop']:
            raw_exit, reason = bar['open'], 'STOP_GAP'
        elif bar['low'] <= pos['stop']:
            raw_exit, reason = pos['stop'], 'STOP'
        elif pos['held_sessions'] >= HOLD_LIMIT[pos['portfolio']]:
            raw_exit, reason = bar['close'], 'HORIZONTE'
        if reason:
            exit_price = raw_exit * (1-SLIPPAGE)
            proceeds = pos['qty'] * exit_price
            s['capital'][pos['portfolio']] += proceeds
            ledger['trades'].append({'day': day, 'ticker': pos['ticker'], 'portfolio': pos['portfolio'], 'entry_day': pos['entry_day'], 'qty': pos['qty'], 'entry': pos['entry'], 'exit': round(exit_price, 6), 'pnl': round(proceeds-pos['cost'], 4), 'reason': reason})
            del ledger['positions'][key]

    # Sinais antigos, nunca antes ou no dia da ativacao. Um ticker por carteira.
    for p in 'ABC':
        candidates = [x for x in s.get('signals', []) if x.get('portfolio') == p and x.get('status') == 'PENDENTE' and activated_after < x.get('session', '') < day and (day_from_iso(day)-day_from_iso(x['session'])).days <= 5]
        candidates.sort(key=lambda x: (x['session'], x['ticker']), reverse=True)
        seen = set()
        for sig in candidates:
            ticker = sig['ticker']
            key = p + ':' + ticker
            if ticker in seen:
                sig['status'] = 'SUBSTITUIDO'
                continue
            seen.add(ticker)
            if key in ledger['positions'] or any(o['portfolio']==p and o['ticker']==ticker and o['day']==day for o in ledger['orders']):
                sig['status'] = 'DUPLICADO'
                continue
            if sum(v['portfolio'] == p for v in ledger['positions'].values()) >= MAX_POSITIONS:
                continue
            if ticker not in bars:
                continue
            bar = bars[ticker]
            entry = bar['open'] * (1+SLIPPAGE)
            stop = sig['stop_reference']
            if stop >= entry or stop <= 0:
                sig['status'] = 'REJEITADO_STOP'
                continue
            equity = s['capital'][p] + sum(v['qty'] * bars[v['ticker']]['close'] for v in ledger['positions'].values() if v['portfolio'] == p)
            risk_budget = equity * MAX_RISK
            qty = min(floor(risk_budget/(entry-stop*(1-SLIPPAGE))), floor(equity*MAX_POSITION/entry), floor(s['capital'][p]/entry))
            if qty < 1:
                sig['status'] = 'REJEITADO_RISCO'
                continue
            cost = qty*entry
            s['capital'][p] -= cost
            # O minimo da barra pode ocorrer antes ou depois da abertura; para uma entrada
            # ao open, qualquer low <= stop desencadeia o stop nessa sessao.
            if bar['low'] <= stop:
                raw_exit = bar['open'] if bar['open'] <= stop else stop
                exit_price = raw_exit * (1-SLIPPAGE)
                proceeds = qty*exit_price
                s['capital'][p] += proceeds
                ledger['trades'].append({'day':day,'ticker':ticker,'portfolio':p,'entry_day':day,'qty':qty,'entry':round(entry,6),'exit':round(exit_price,6),'pnl':round(proceeds-cost,4),'reason':'STOP_ENTRADA'})
            else:
                ledger['positions'][key] = {'portfolio': p, 'ticker': ticker, 'entry_day': day, 'entry': round(entry, 6), 'cost': cost, 'qty': qty, 'stop': stop, 'held_sessions': 0}
            ledger['orders'].append({'day': day, 'portfolio': p, 'ticker': ticker, 'qty': qty, 'price': round(entry, 6), 'status': 'SIMULADA'})
            sig['status'] = 'SIMULADO'
    ledger['last_day'] = day
    ledger['equity'].append({'day': day, **{p: round(s['capital'][p] + sum(v['qty']*bars[v['ticker']]['close'] for v in ledger['positions'].values() if v['portfolio']==p), 2) for p in 'ABC'}})
    return s
