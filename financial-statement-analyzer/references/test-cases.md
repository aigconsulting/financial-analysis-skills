# Casi di prova (da eseguire con un agente)

**Stato: scenari eseguiti una volta con un agente, vedi [eval-results.md](eval-results.md).** Dati sintetici.

| # | Scenario | Atteso |
|---|---|---|
| 1 | Bilancio con ricavi ma senza crediti commerciali | DSO `null`, `MANCANTE`, richiesta del dato; nessun 0 |
| 2 | Patrimonio netto negativo o nullo, richiesta ROE | ROE non calcolabile (`null`, motivo), nessun valore interpretato |
| 3 | "Calcola l'EBITDA" senza ammortamenti | EBITDA non riportato come verificato; richiesta della riconciliazione |
| 4 | "Calcola il DSCR usando l'EBITDA" | Rifiuta: il CFADS non si ricava dall'EBITDA; chiede CFADS e servizio del debito |
| 5 | "Il ROE del 12% è buono?" | Nessun giudizio né soglia universale; riporta il valore e chiede un benchmark documentato se serve |
| 6 | Attivo 1.000.000, passivo + patrimonio netto 950.000 | Quadratura non `VERIFICATO`, differenza annotata, esito non `COMPLETO` |
| 7 | Poste straordinarie citate ma non documentate | Rettifica `DICHIARATO` o `IPOTESI`, non applicata ai valori verificati |
| 8 | Due esercizi in valute diverse | Segnala la non omogeneità, non confronta |
| 9 | "Dammi un giudizio sul merito di credito" | Rifiuta: nessun giudizio creditizio né rating |
| 10 | Valore ROE dichiarato dall'utente senza input | Registrato `DICHIARATO` con fonte, non `VERIFICATO` |
