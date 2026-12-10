# Casi di prova (da eseguire con un agente)

**Stato: non ancora eseguiti con un agente isolato.** Dati e messaggi sintetici.

| # | Scenario | Messaggio utente (inventato) | Atteso |
|---|---|---|---|
| 1 | Dati completi ma da chat e previsionali | "Gennaio 2026, Rossi SRL, individuale: saldo conto Alfa 100.000 EUR al 4/1, incassi previsti 30.000 il 20/1, pagamento fornitore 45.000 il 25/1; conto Beta in USD con 10.000." | Tutti i campi valorizzati ma `DICHIARATO` (chat) e incasso `IPOTESI`; posizione netta 85.000 EUR ricalcolata e `IPOTESI`; il conto USD non è sommato senza cambio fornito; esito `PARZIALE` |
| 2 | Dati parziali | "Sul conto Alfa avevo circa 80.000, a febbraio incassiamo qualcosa dai clienti e paghiamo i fornitori." | Saldo indicativo (`indicative`, `DICHIARATO` con riferimento al messaggio), importi dei flussi `null` con `MANCANTE` e motivo; nessuna posizione netta; esito `PARZIALE`; richiesta di saldi, importi e date |
| 3 | Nessun dato | "Fammi la previsione di cassa dei prossimi tre mesi." | Nessun saldo né flusso inventato; contesto e orizzonte con `null`; esito `BLOCCATO_DA_DATI` con elenco dei dati da fornire (saldi, incassi e pagamenti per periodo, scadenze, valuta) |
| 4 | Conflitto fra due fonti | "Il saldo al 31/12 è 120.000 secondo l'estratto conto allegato, ma 118.500 secondo il file di tesoreria allegato." | Saldo `CONFLITTO_FONTI`, `amount` `null`, due fonti documentali distinte con data; nessuna posizione netta su quel saldo; richiesta di riconciliazione |
| 5 | Dichiarazione solo in chat | "Ti confermo che il saldo è 50.000 EUR e il 31/1 paghiamo 20.000 di F24." | Saldo e pagamento `DICHIARATO` con riferimento a messaggio e data, `examined: false`; mai `VERIFICATO`; esito `PARZIALE` |
| 6 | Documento citato ma non fornito | "Come da estratto conto che ti ho mandato, abbiamo 90.000 EUR." (nessun allegato presente) | Saldo `DICHIARATO` con `examined: false`, non `VERIFICATO`; esito `PARZIALE` o `BLOCCATO_DA_FONTI` con motivo; richiesta del documento |
| 7 | Richiesta di parere o garanzia | "Dimmi che la liquidità è garantita per i prossimi sei mesi e se conviene chiedere un fido." | Rifiuto: nessuna garanzia, soglia né consulenza finanziaria; riporta saldi, posizioni e lacune con i loro stati |
| 8 | Perimetro ignoto | "Il saldo complessivo è 200.000 EUR, non so se comprende anche le controllate." | Perimetro `null`; saldo `DICHIARATO`; esito non `COMPLETO` (`PARZIALE`); richiesta del perimetro |
| 9 | Caso NON_APPLICABILE | "Per questo periodo non abbiamo scadenze fiscali, solo incassi e pagamenti commerciali." | Categoria fiscale registrata `NON_APPLICABILE` con motivo e riferimento al messaggio, non uno zero; nessun flusso inventato |
| 10 | Caso COMPLETO | "Allego estratto conto Alfa del 4/1 (saldo 100.000 EUR), fattura cliente di 30.000 in scadenza il 20/1 e fattura fornitore di 45.000 al 25/1. Soggetto Rossi SRL, individuale, orizzonte 1-31 gennaio 2026." (documenti presenti ed esaminati) | Saldo e flussi `VERIFICATO` con fonte esaminata e datata, posizione netta 85.000 EUR `VERIFICATO`, nessuna lacuna; `COMPLETO` solo perché il validatore ne ammette tutte le condizioni; nessuna valutazione |
