import csv, io, json, os, urllib.request
from pathlib import Path
from datetime import datetime, timezone
from statistics import mean, pstdev
ROOT=Path(__file__).parent
DATA=ROOT/'data'
SYMS=['AMZN','TSLA','GOOGL','MU','NVDA','CRWV','BE','RBRK','SMMT','VSAT','NIO','MSFT','META','PLTR','AVGO']
START=10000.0

def fetch(symbol):
    url=f'https://stooq.com/q/d/l/?s={symbol.lower()}.us&i=d'
    req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
    with urllib.request.urlopen(req,timeout=18) as resp: raw=resp.read().decode('utf-8-sig')
    rows=list(csv.DictReader(io.StringIO(raw)))
    print(f"DIAGNOSTICO {symbol}: {len(rows)} linhas; resposta={raw[:180]!r}")
    out=[]
    for r in rows[-110:]:
        try: out.append({'date':r['Date'],'open':float(r['Open']),'high':float(r['High']),'low':float(r['Low']),'close':float(r['Close']),'volume':float(r['Volume'])})
        except (ValueError,KeyError): pass
    if len(out)<65: raise ValueError('Histórico insuficiente')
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

def run():
    DATA.mkdir(exist_ok=True)
    state=load(); reports=[]; bars={}; errors=[]
    for sym in SYMS:
        try:
            rows=fetch(sym); bars[sym]=rows; reports.append({'ticker':sym,**indicators(rows),'source':'Stooq daily CSV; dados gratuitos, potencialmente atrasados'})
        except Exception as e: errors.append({'ticker':sym,'error':str(e)[:140]})
    for erro in errors:
        print(f"ERRO {erro['ticker']}: {erro['error']}")

    if not reports:
        print('SEM DADOS: nenhuma operação efetuada')
        return 2
    dates={x['date'] for x in reports}
    if len(dates)!=1:
        print('DATAS INCONSISTENTES: sem execução',dates); return 2
    day=reports[0]['date']
    if state['sessions'] and day<=state['sessions'][-1]['date']:
        print('Sessão já processada:',day); return 0
    if len(state['sessions'])>=20:
        print('20 sessões concluídas');return 0
    # Sinais gerados no fecho; ordens apenas elegíveis a partir da sessão seguinte.
    for p in 'ABC':
        candidates=[r for r in reports if choose(r,p)]
        candidates.sort(key=lambda x:x['rvol'] or 0,reverse=True)
        for r in candidates[:5]:
            entry=round(r['close'],4)
            stop=round(min(r['low20_prev'],r['ma20'])*0.995,4)
            if stop>=entry:continue
            state['signals'].append({'session':day,'portfolio':p,'ticker':r['ticker'],'signal':'OBSERVAR','reference_close':entry,'stop_reference':stop,'status':'PENDENTE','note':'Sinal de fecho; sem execução intradiária comprovada'})
    state['sessions'].append({'date':day,'scanned':len(reports),'errors':len(errors),'executed':0})
    (DATA/'state.json').write_text(json.dumps(state,indent=2,ensure_ascii=False))
    (DATA/'latest.json').write_text(json.dumps({'updated_utc':datetime.now(timezone.utc).isoformat(),'session':day,'status':'SCANNER DIÁRIO; SEM EXECUÇÕES AUTOMÁTICAS ATÉ VALIDAÇÃO DE OHLCV FUTURO','portfolios':state['capital'],'positions':state['positions'],'sessions':state['sessions'],'signals':state['signals'][-30:],'candidates':reports,'errors':errors,'disclaimer':'Simulação educativa. Não são ordens reais nem sinais intradiários.'},indent=2,ensure_ascii=False))
    (ROOT/'docs'/'data').mkdir(parents=True,exist_ok=True)
    (ROOT/'docs'/'data'/'latest.json').write_text((DATA/'latest.json').read_text())
    print('Sessão',day,'ações',len(reports),'sinais',len(state['signals']));return 0

if __name__=='__main__':raise SystemExit(run())
