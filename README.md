# Copiloto cloud gratuito — versão inicial segura

**Estado:** pronto para publicação, NÃO publicado nem ligado a contas externas.

## O que faz
- Pesquisa diariamente preços OHLCV de uma lista inicial de 15 ações, via Stooq (sem API paga).
- Calcula Bollinger (20, 2 desvios), RSI14, MACD(12,26,9), médias 20/50 e volume relativo.
- Produz sinais **OBSERVAR** separados por A (antecipação), B (confirmação) e C (tendência).
- Guarda um histórico por sessão e termina após 20 sessões de dados novas.
- Não abre posições virtuais automaticamente nesta versão: falta testar execução no dia seguinte com dados cronológicos fiáveis. Nenhum sinal é apresentado como ordem executada.
- Não recolhe notícias automaticamente; precisa de integração futura com fonte RSS/licenciada.

## Publicar apenas pelo navegador, sem instalação
1. Criar conta em https://github.com e ativar autenticação de dois fatores.
2. Criar um repositório **público** chamado `copiloto-virtual` (GitHub Pages gratuito requer repositório público no plano Free).
3. Enviar os ficheiros desta pasta para a raiz do repositório, **incluindo** `.github/workflows/daily.yml` (ao carregar ZIP, extrair primeiro no navegador/gestor de ficheiros; o GitHub não extrai ZIP automaticamente). Uma alternativa é usar o editor web do GitHub para criar os ficheiros.
4. Em Settings > Actions > General, autorizar GitHub Actions e, em Workflow permissions, escolher Read and write permissions, se necessário.
5. Em Actions > Copiloto scan diario > Run workflow, executar uma vez. Verificar os logs e se `data/latest.json` foi criado. A primeira execução exige ligação à Stooq e pode falhar; nesse caso não haverá operações inventadas.
6. Em Settings > Pages, selecionar Deploy from a branch, branch `main`, pasta `/docs`.
7. O painel ficará em `https://UTILIZADOR.github.io/copiloto-virtual/` após publicação. O ficheiro `docs/data/latest.json` é publicado no site.
8. Confirmar no separador Actions que os agendamentos funcionam; o GitHub pode atrasar ou suspender tarefas agendadas. O cron corre às 23:30 UTC de segunda a sexta, após o fecho normal americano, e não garante processamento em feriados.

## Privacidade e custos
- **Tudo num repositório público é visível por terceiros**, incluindo os resultados das carteiras e os ficheiros de dados. Não publicar nomes, telefones, chaves API, credenciais, contas reais ou documentação privada do clube.
- O GitHub Free disponibiliza Pages em repositórios públicos e Actions gratuitos em runners padrão para repositórios públicos, sujeitos a políticas e limites. Não ativar serviços pagos.
- Se quiser histórico privado, escolher repositório privado e dispensar Pages público: as Actions têm uma quota gratuita, mas o painel público não ficará disponível no GitHub Free.

## Limitações críticas
- Fonte Stooq pode falhar, ter preços ajustados ou atrasados e não disponibiliza pré-mercado nem feed de notícias.
- Um scanner que corre após o fecho **não antecipa** movimentos intradiários desse dia.
- O código não está ligado ao GPT personalizado e não pode invocar diretamente o Copiloto do ChatGPT.
- Falta implementar um motor de execução virtual conservador validado com barras da sessão seguinte, stop/gap, custos e persistência de posições. O capital permanece intacto até essa fase.
- O GitHub Actions não é um servidor permanente nem garante execução ao minuto.

## Fontes de preços e documentação
- https://stooq.com/q/d/l/?s=amzn.us&i=d
- https://docs.github.com/en/actions
- https://docs.github.com/en/pages
