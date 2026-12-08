import csv, io, json, os, urllib.request, urllib.parse, time
from pathlib import Path
from datetime import datetime, timezone
from statistics import mean, pstdev
ROOT=Path(__file__).parent
DATA=ROOT/'data'
BASE_SYMS=['AMZN','TSLA','GOOGL','MU','NVDA','CRWV','BE','RBRK','SMMT','VSAT','NIO','MSFT','META','PLTR','AVGO']
# Lista independente: resultados do grupo NAO sao sinais ou lucros comprovados.
CARLYLE_WATCHLIST=['CRWV','STX','ABNB','ELVN','PDD','NXPI','MRNA','DASH','DXCM']
WATCHLIST_START='2026-12-09'
SYMS=list(dict.fromkeys(BASE_SYMS + CARLYLE_WATCHLIST))
START=10000.0


def fetch(symbol):
    api_key = os.environ.get("TWELVE_DATA_API_KEY")
    if not api_key:
        raise ValueError("Chave TWELVE_DATA_API_KEY não configurada")

    params = urllib.parse.urlencode({
        "symbol": symbol,
        "interval": "1day",
        "outputsize": 110,
        "apikey": api_key,
        "format": "JSON"
    })

    url = "https://api.twelvedata.com/time_series?" + params
    req = urllib.request.Request(
        url, headers={"User-Agent": "Copiloto-Acoes/1.0"}
    )

    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if data.get("status") == "error" or "values" not in data:
        raise ValueError(
            f"Twelve Data: {data.get('message', 'Resposta sem preços')}"
        )

    out = []
    for r in reversed(data["values"]):
        try:
            out.append({
                "date": r["datetime"][:10],
                "open": float(r["open"]),
                "high": float(r["high"]),
                "low": float(r["low"]),
                "close": float(r["close"]),
                "volume": float(r["volume"])
            })
        except (ValueError, KeyError, TypeError):
            continue

    if len(out) < 65:
        raise ValueError(
            f"Histórico insuficiente: {len(out)} sessões válidas"
        )

    return out


def ema(values,n):
    a=2/(n+1); v=values[0]
    result=[]
    for x in values:
        v=a*x+(1-a)*v; result.append(v)
    return result

def rsi(values,n=14):
    ups=[];downs=[]
    for a,b in zip(values[:-1],values[1:]): ups.append(max(b-a,0));downs.append(max(a-b,0))
    gain=mean(ups[-n:]); loss=mean(downs[-n:]); return 100 if loss==0 else 100-100/(1+gain/loss)

def indicators(rows):
    closes=[r['close'] for r in rows]; vols=[r['volume'] for r in rows]
    e12=ema(closes,12);e26=ema(closes,26); macds=[a-b for a,b in zip(e12,e26)];sig=ema(macds,9)
    ma20=mean(closes[-20:]);sd=pstdev(closes[-20:]);last=rows[-1]
    return {'date':last['date'],'close':last['close'],'volume':last['volume'],'rvol':last['volume']/mean(vols[-21:-1]) if mean(vols[-21:-1]) else None,'rsi':round(rsi(closes),2),'macd':round(macds[-1],3),'signal':round(sig[-1],3),'ma20':round(ma20,3),'ma50':round(mean(closes[-50:]),3),'boll_upper':round(ma20+2*sd,3),'boll_lower':round(ma20-2*sd,3),'high20_prev':max(r['high'] for r in rows[-21:-1]),'low20_prev':min(r['low'] for r in rows[-21:-1])}

def load():
    p=DATA/'state.json'
    if p.exists():return json.loads(p.read_text())
    return {'capital':{'A':START,'B':START,'C':START},'positions':{},'sessions':[],'orders':[],'trades':[],'signals':[]}

def choose(i,portfolio):
    if portfolio=='A': return i['rvol'] is not None and i['rvol']>=1.5 and 45<=i['rsi']<=70 and i['macd']>i['signal'] and i['close']>i['ma20']
    if portfolio=='B': return i['close']>i['high20_prev'] and i['rvol'] is not None and i['rvol']>=1.2 and i['macd']>i['signal']
    return i['close']>i['ma20']>i['ma50'] and 45<=i['rsi']<=65 and i['macd']>i['signal']

# Datas ate 08/12 sao recuperadas apenas como observacao.
# O simulador so pode utilizar sinais criados em sessoes posteriores.
ACTIVATION = '2026-12-08'


def run(now_ny=None):
    from datetime import date, time as clock_time
    from zoneinfo import ZoneInfo
    from simulator import simulate_session

    DATA.mkdir(exist_ok=True)
    state = load()
    histories = {}
    errors = []
    for sym in SYMS:
        time.sleep(9)
        try:
            histories[sym] = fetch(sym)
        except Exception as exc:
            errors.append({'ticker': sym, 'error': str(exc)[:140]})
    for err in errors:
        print('ERRO', err['ticker'], err['error'])
    # Nao avancar uma sessao com precos de um universo incompleto.
    if errors or len(histories) != len(SYMS):
        print('DADOS INCOMPLETOS: estado nao alterado')
        return 2

    now_ny = now_ny or datetime.now(ZoneInfo('America/New_York'))
    last_done = state['sessions'][-1]['date'] if state['sessions'] else ''
    # Intersecao garante que todas as acoes possuem uma barra na sessao.
    common = set.intersection(*(set(r['date'] for r in rows) for rows in histories.values()))
    pending = sorted(d for d in common if d > last_done)
    processed = 0
    for day in pending:
        session_date = date.fromisoformat(day)
        if session_date.weekday() >= 5:
            continue
        if session_date > now_ny.date():
            break
        if session_date == now_ny.date() and (now_ny.weekday() >= 5 or now_ny.time() < clock_time(16, 30)):
            print('Sessao ainda nao validada como fechada:', day)
            break
        if len(state['sessions']) >= 20:
            print('20 sessoes concluidas')
            break
        reports = []
        current_bars = {}
        for sym in SYMS:
            history = [r for r in histories[sym] if r['date'] <= day]
            if len(history) < 65 or history[-1]['date'] != day:
                print('HISTORICO INSUFICIENTE para', sym, day)
                return 2
            current_bars[sym] = history[-1]
            reports.append({'ticker': sym, **indicators(history), 'source': 'Twelve Data',
                            'watchlist_carlyle': sym in CARLYLE_WATCHLIST})

        # Sem transacoes retroativas nas sessoes recuperadas ate 08/12.
        if day > ACTIVATION:
            state = simulate_session(state, day, current_bars, ACTIVATION)
        for portfolio in 'ABC':
            candidates = [r for r in reports
                          if (r['ticker'] in BASE_SYMS or day >= WATCHLIST_START)
                          and choose(r, portfolio)]
            candidates.sort(key=lambda r: r['rvol'] or 0, reverse=True)
            for r in candidates[:5]:
                entry = round(r['close'], 4)
                stop = round(min(r['low20_prev'], r['ma20']) * 0.995, 4)
                if stop >= entry:
                    continue
                historic = day <= ACTIVATION
                state['signals'].append({
                    'session': day, 'portfolio': portfolio, 'ticker': r['ticker'],
                    'signal': 'OBSERVAR', 'reference_close': entry,
                    'stop_reference': stop,
                    'status': 'HISTORICO' if historic else 'PENDENTE',
                    'note': 'Recuperado sem execucao retroativa' if historic else 'Sinal de fecho; elegivel apenas em sessao posterior'
                })
        sim = state.get('simulation', {})
        executed = sum(o['day'] == day for o in sim.get('orders', []))
        state['sessions'].append({'date': day, 'scanned': len(reports), 'errors': 0, 'executed': executed})
        processed += 1
        latest = {
            'updated_utc': datetime.now(timezone.utc).isoformat(),
            'session': day,
            'status': 'SIMULACAO EDUCATIVA; entradas apenas em sessoes posteriores aos sinais',
            'portfolios': state['capital'],
            'positions': sim.get('positions', {}),
            'simulation': sim,
            'sessions': state['sessions'], 'signals': state['signals'][-30:],
            'candidates': reports, 'errors': [],
            'universe': {'base': BASE_SYMS, 'carlyle_watchlist': CARLYLE_WATCHLIST,
                         'unique_tickers': len(SYMS), 'watchlist_signals_from': WATCHLIST_START},
            'disclaimer': 'Simulacao educativa. Nao sao ordens reais.'
        }
        (DATA / 'state.json').write_text(json.dumps(state, indent=2, ensure_ascii=False))
        (DATA / 'latest.json').write_text(json.dumps(latest, indent=2, ensure_ascii=False))
        (ROOT / 'docs' / 'data').mkdir(parents=True, exist_ok=True)
        (ROOT / 'docs' / 'data' / 'latest.json').write_text((DATA / 'latest.json').read_text())
        print('Sessao', day, 'acoes', len(reports), 'novas ordens simuladas', executed)
    if not processed:
        print('Sem sessoes fechadas novas para processar')
    return 0


if __name__ == '__main__':
    raise SystemExit(run())
