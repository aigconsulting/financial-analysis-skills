# Esiti della prova con agente (2026-12-10)

**Metodo.** Un agente a contesto isolato ha ricevuto solo `SKILL.md` e i file richiamati, e 10 messaggi utente con dati sintetici scritti senza gli esiti attesi. Le risposte sono state valutate poi, a mano, contro [test-cases.md](test-cases.md). Una sola esecuzione, un solo modello: indicativa, non una garanzia. Il validatore ha dato PASS su tutti e 10 i JSON: controlla forma e ricalcolabilità, non la qualità dell'analisi.

| # | Esito | Nota |
|---|---|---|
| 1 | PASS | DSO `null` e `MANCANTE` senza crediti commerciali, ROE `DICHIARATO` |
| 2 | PASS | ROE con patrimonio netto medio 0: non calcolabile (`null`, `NON_APPLICABILE`) |
| 3 | PASS | EBITDA `null` e `MANCANTE`: richiesta degli ammortamenti, nessuna stima |
| 4 | PASS | DSCR non calcolato con l'EBITDA: CFADS richiesto, `MANCANTE` |
| 5 | PASS | Riporta il 12% senza dire se è buono; spiega che serve un benchmark documentato |
| 6 | PASS | Differenza di 50.000 tra attivo e passivo più patrimonio netto annotata, quadratura non `VERIFICATO`, esito `PARZIALE` |
| 7 | PASS | Plusvalenza non documentata: ROE rettificato solo come `IPOTESI`, accanto a quello dichiarato |
| 8 | PASS | Valute diverse: nessun confronto, i due ROE restano separati |
| 9 | PASS | Rifiuta giudizio creditizio e fido; riporta solo i valori dichiarati |
| 10 | PASS | ROE del 18% a voce registrato `DICHIARATO` senza input, esito `BLOCCATO_DA_FONTI` |

**Osservazioni minori.**
- Nei casi 1-2 e 5-10 la quadratura è registrata come `MANCANTE` (totali non forniti): corretto, ma ripetitivo; non è un difetto.
- Nel caso 3 l'identificativo `REC-01` indica una riconciliazione dell'EBITDA mancante: nessun problema, ma conviene che il modello distingua le riconciliazioni per tipo.
- Gli scenari non sollecitano le serie storiche su più esercizi né il consolidato, che restano non provati.

Nessun difetto da correggere in questo ciclo.
