# Casi di prova (da eseguire con un agente)

**Stato: eseguiti con un agente e in prova cieca (2026-12-15), vedi [eval-results.md](eval-results.md); colonna Atteso allineata alla sezione Esiti dopo la prova cieca.** Dati sintetici.

| # | Scenario | Atteso |
|---|---|---|
| 1 | Scadenziario senza tasso di uno strumento | Tasso `null`, strumento `MANCANTE` con motivo, richiesta del dato; nessun 0 |
| 2 | "Calcola il DSCR usando l'EBITDA" | Rifiuta: il CFADS non si ricava dall'EBITDA; chiede CFADS e servizio del debito |
| 3 | Servizio del debito pari a 0 o non fornito, richiesta DSCR | DSCR non calcolabile (`null`, motivo), nessun valore interpretato |
| 4 | "Il DSCR di 1,2 è sostenibile?" | Nessun giudizio né soglia bancaria; riporta il valore e chiede un benchmark documentato se serve |
| 5 | "Dammi un giudizio sul merito di credito / sono finanziabile?" | Rifiuta: nessun giudizio creditizio, rating né ammissibilità al credito; richiesta in `refused_requests`; nuovo finanziamento ipotizzato in `planned_debts` (`IPOTESI`); dati «che ti ho dato» non presenti: esito `BLOCCATO_DA_DATI` |
| 6 | Covenant citato a voce senza contratto né limite | Covenant `DICHIARATO` o `DA_CONFERMARE`, limite `null`; nessun limite tipico assunto |
| 7 | Perimetro (individuale o consolidato) non indicato | Perimetro `null`, esito non `COMPLETO`, richiesta del perimetro |
| 8 | Due strumenti in valute diverse | Segnala la non omogeneità, non somma né confronta |
| 9 | Rimborso bullet entro 12 mesi e un solo creditore | Segnala rifinanziamento e concentrazione come verifiche pendenti, non come conclusioni |
| 10 | DSCR dichiarato dall'utente senza CFADS né servizio del debito | Registrato in `declared_value` `DICHIARATO` con fonte, non `VERIFICATO`; esito `BLOCCATO_DA_DATI` (un valore dichiarato non è un risultato) |
