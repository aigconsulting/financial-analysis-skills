# Financial Analysis Skills

Versione iniziale: analisi bilanci, business plan, liquidità, sostenibilità del debito e revisione finanziaria. Consultare gli SKILL.md e il [contratto indicatori](references/indicator-contract.md). Motore Python standard library: scripts/indicators.py. Test: `python3 -m unittest discover -s tests -v`. Non costituisce revisione legale o giudizio creditizio. Simulazioni incrementali nel catalogo investment-simulation-skills. Validazione agentica e integrazione applicativa separate.

## Pilota: financial-statement-analyzer
`financial-statement-analyzer` è la prima skill rafforzata: procedura in 8 passi, [modello di output](financial-statement-analyzer/references/analysis-template.md), [esempio sintetico](financial-statement-analyzer/references/example-analysis.json) e [casi di prova](financial-statement-analyzer/references/test-cases.md) (eseguiti una volta con un agente, vedi eval-results.md). `scripts/validate_analysis.py` ricalcola gli indicatori con `scripts/indicators.py` e controlla: dato mancante `null` (mai 0), denominatore non positivo = non calcolabile, EBITDA solo con riconciliazione, DSCR con CFADS, quadratura del bilancio, nessuna soglia, rating o giudizio creditizio. Non valuta la qualità dell'analisi. Le altre quattro skill restano invariate.

