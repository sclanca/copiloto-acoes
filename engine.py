        d -= timedelta(days=1)
    return d.isoformat()


def run():
    DATA.mkdir(exist_ok=True)
    state = load()
    reports, bars, errors = [], {}, []
    for sym in SYMS:
        time.sleep(9)
        try:
            rows = fetch(sym)
            bars[sym] = rows
        except Exception as exc:
            errors.append({'ticker': sym, 'error': str(exc)[:140]})
    for error in errors:
        print(f"ERRO {error['ticker']}: {error['error']}")

    # Nao permitir precos em falta ou datas desencontradas numa simulacao.
    if len(bars) != len(SYMS):
        print('DADOS INCOMPLETOS: nao foi alterado o estado')
        return 2
    by_symbol = {sym: {r['date']: r for r in rows} for sym, rows in bars.items()}
    common_dates = set.intersection(*(set(d) for d in by_symbol.values()))
    cutoff = closed_cutoff_ny()
    last_saved = state['sessions'][-1]['date'] if state.get('sessions') else ''
    missing = sorted(d for d in common_dates if last_saved < d <= cutoff)
    if not missing:
        print('Sem sessoes fechadas novas. Ultima guardada:', last_saved, 'limite:', cutoff)
        return 0
    if len(state.get('sessions', [])) + len(missing) > 20:
        missing = missing[:max(0, 20-len(state.get('sessions', [])))]
    if not missing:
        print('20 sessoes concluidas')
        return 0

    from simulator import simulate_session
    # Sessao historica recuperada: apenas observacao. Nenhuma ordem retroativa.
    # A primeira sessao processada numa execucao com mais de um dia em atraso
    # nao deve ser negociada com informacao que so conhecemos hoje.
    for day in missing:
        historical = day != missing[-1] or day < cutoff
        day_bars = {sym: by_symbol[sym][day] for sym in SYMS}
        day_reports = []
        for sym in SYMS:
            rows = [r for r in bars[sym] if r['date'] <= day]
            if len(rows) < 65:
                print('Historico insuficiente para', sym, day)
                return 2
            day_reports.append({'ticker': sym, **indicators(rows), 'source': 'Twelve Data'})
        # Nao simular em dias recuperados retroativamente. Se houver
        # posicoes abertas, parar: seria necessario reconstituir OHLCV fielmente.
        if historical and state.get('simulation', {}).get('positions'):
            print('RECONCILIACAO NECESSARIA: posicoes abertas e dia em atraso:', day)
            return 2
        if not historical:
            state = simulate_session(state, day, day_bars, '2026-12-06')
        for portfolio in 'ABC':
            candidates = [r for r in day_reports if choose(r, portfolio)]
            candidates.sort(key=lambda x: x['rvol'] or 0, reverse=True)
            for r in candidates[:5]:
                entry = round(r['close'], 4)
                stop = round(min(r['low20_prev'], r['ma20']) * 0.995, 4)
                if stop >= entry:
                    continue
                state['signals'].append({
                    'session': day, 'portfolio': portfolio, 'ticker': r['ticker'],
                    'signal': 'OBSERVAR', 'reference_close': entry,
                    'stop_reference': stop,
                    'status': 'HISTORICO_NAO_EXECUTAVEL' if historical else 'PENDENTE',
                    'note': 'Recuperado sem ordens retroativas' if historical else 'Sinal no fecho; entrada apenas em sessao posterior'
                })
        state['sessions'].append({'date': day, 'scanned': len(day_reports), 'errors': 0,
                                  'executed': sum(o['day'] == day for o in state.get('simulation', {}).get('orders', []))})
        reports = day_reports
        print('Sessao', day, 'acoes', len(day_reports), 'sinais acumulados', len(state['signals']),
              'historico' if historical else 'ao vivo')

    (DATA/'state.json').write_text(json.dumps(state, indent=2, ensure_ascii=False))
    latest = {
        'updated_utc': datetime.now(timezone.utc).isoformat(),
        'session': missing[-1],
        'status': 'SIMULACAO EDUCATIVA; historico recuperado sem ordens retroativas',
        'portfolios': state['capital'],
        'positions': state.get('simulation', {}).get('positions', {}),
        'simulation': state.get('simulation', {}),
        'sessions': state['sessions'], 'signals': state['signals'][-30:],
        'candidates': reports, 'errors': errors,
        'disclaimer': 'Simulacao educativa. Nao sao ordens reais.'
    }
    (DATA/'latest.json').write_text(json.dumps(latest, indent=2, ensure_ascii=False))
    target = ROOT/'docs'/'data'/'latest.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text((DATA/'latest.json').read_text())
    return 0


if __name__ == '__main__':
    raise SystemExit(run())
