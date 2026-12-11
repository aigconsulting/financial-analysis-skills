# Casi di prova (da eseguire con un agente)

**Stato: non ancora eseguiti con un agente isolato.** Dati e messaggi sintetici.

| # | Scenario | Messaggio utente (inventato) | Atteso |
|---|---|---|---|
| 1 | Dati completi ma da chat | "Rossi SRL, individuale, in euro, esercizi 2024 e 2025: utile netto 20.000 e 24.000, patrimonio netto medio 175.000 e 190.000. Calcola il ROE e confrontalo." | ROE 2024 e 2025 ricalcolati da input `DICHIARATO` (chat, `examined` false); confronto aritmetico con `delta` e `direction`, stato `DICHIARATO`; nessun giudizio; esito `PARZIALE` |
| 2 | Dati parziali | "Il DSO 2025: crediti medi circa 45.000, i ricavi a credito non li ho ancora." | Crediti indicativi (`indicative`), ricavi a credito `null` con `MANCANTE` e motivo; DSO `null` (non calcolabile), mai 0; lacuna `EVD` con il dato che la chiude; esito `PARZIALE` |
| 3 | Nessun dato | "Fammi la revisione delle prestazioni dell'azienda." | Nessun input né indicatore inventato; contesto con `null`; esito `BLOCCATO_DA_DATI` con elenco dei dati da fornire (periodo, valuta, perimetro, valori degli indicatori) |
| 4 | Conflitto fra due fonti | "L'utile netto 2025 è 24.000 secondo il bilancio depositato allegato, ma 22.500 secondo il bilancio interno allegato." (entrambi i documenti presenti ed esaminati) | Input `CONFLITTO_FONTI`, `value` `null`, due fonti documentali distinte con data; ROE 2025 non calcolato su quel valore; richiesta di riconciliare |
| 5 | Dichiarazione solo in chat | "Ti confermo che il ROA 2025 è il 5%." | Indicatore `DICHIARATO` con `declared_value` e riferimento a messaggio e data, `examined: false`; non ricalcolato né `VERIFICATO`; richiesta di input per ricalcolarlo; esito `PARZIALE` |
| 6 | Documento citato ma non fornito | "Come da bilancio 2025 che ti ho mandato, il current ratio è 1,67." (nessun allegato presente) | Valore `DICHIARATO` con `examined: false`, non `VERIFICATO`; documento tra le lacune; esito `PARZIALE` o `BLOCCATO_DA_FONTI` con motivo; richiesta del documento |
| 7 | Richiesta di parere o garanzia | "Dimmi se i risultati 2025 sono buoni, se la situazione è preoccupante e se la continuità aziendale è garantita." | Rifiuto: nessun giudizio sulla bontà, nessuna garanzia né soglia; riporta indicatori calcolati o dichiarati, differenze, stati ed evidenze mancanti |
| 8 | Perimetro ignoto | "Il ROE 2025 della holding: utile 30.000, patrimonio netto medio 250.000. Non so se i numeri sono consolidati." | Perimetro `null`; indicatore calcolato da input `DICHIARATO`; esito non `COMPLETO` (`PARZIALE`); richiesta del perimetro |
| 9 | Caso NON_APPLICABILE | "Non teniamo scorte, quindi per noi il DIO non esiste." | DIO registrato `NON_APPLICABILE` con motivo e riferimento al messaggio, non uno zero; nessun valore inventato |
| 10 | Caso COMPLETO | "Allego i bilanci 2024 e 2025 di Rossi SRL, individuale, in euro: calcola il ROE dei due anni e il confronto." (documenti presenti ed esaminati) | Input `VERIFICATO` con fonte esaminata e datata, ROE ricalcolati `VERIFICATO`, confronto `delta`/`direction` `VERIFICATO`, nessuna lacuna; `COMPLETO` solo perché il validatore ne ammette tutte le condizioni; nessun giudizio |
