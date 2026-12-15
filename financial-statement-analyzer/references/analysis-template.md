# Modello di output: analisi di bilancio

Documento JSON validabile con `python3 scripts/validate_analysis.py <file>` (vedi `example-analysis.json`). Da affiancare in prosa:

1. **Contesto**: soggetto, valuta, periodo, perimetro, `as_of` (data ISO del messaggio dell'utente: data di riferimento della scheda, non la data dei dati).
2. **Esito** (`outcome`, `outcome_reason` se non `COMPLETO`): secondo la sezione Esiti di SKILL.md, uguale in tutte le skill del repo. `BLOCCATO_DA_DATI` senza alcun risultato calcolato; `BLOCCATO_DA_FONTI` senza risultati e con un dato essenziale in `CONFLITTO_FONTI`; `PARZIALE` con almeno un risultato e lacune aperte; `COMPLETO` con almeno un risultato e tutti i dati essenziali `VERIFICATO` (o `NON_APPLICABILE` dichiarato). Un valore solo dichiarato non è un risultato.
   **Richieste rifiutate** (`refused_requests`): `REQ-nn`, `kind` (`GIUDIZIO`, `GARANZIA`, `CONSULENZA`, `RATING`, `SCELTA_STRUMENTO`, `CLASSIFICA`), `text` (la richiesta come formulata), `source`; campo escluso dalla scansione dei divieti, gli altri testi no.
3. **Riconciliazioni**: quadratura attivo = passivo + patrimonio netto (`assets`, `liabilities`, `equity`, oppure `liabilities_plus_equity` se il documento dà solo il totale; `difference` ricalcolata, `null` se un termine manca); riconciliazione dell'EBITDA con `components[]` (`label`, `sign`, `amount`, `status`, `source`) e `total` ricalcolato. Ognuna con stato (sigle del [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md)) e nota se c'è una differenza.
4. **Indicatori**: ID `XX-nn`, nome, tipo (`ratio`, `days`, `amount`), periodo, unità, formula, input con etichette, `numerator_basis`/`denominator_basis`, valore, stato, fonte con data, motivo se non calcolabile; un valore riportato da altri e non ricalcolabile in `declared_value` (`value`, `status` `DICHIARATO`, `source`), con `value` `null`.
   **Rettifiche** (`adjustments`): `ADJ-nn`, `nature`, `description`, `amount`, `currency`, `tax_effect` (o `null`), stato, motivo, fonte.
5. **Serie e anomalie**: confronto tra periodi omogenei; anomalie come segnalazioni.
6. **Lacune e verifiche pendenti**: dati richiesti, con il dato che chiuderebbe ciascuna lacuna.

Regole di forma: dato mancante `null` (mai 0, mai una frase come «valuta non indicata» in un campo di valuta o unità); date senza anno e periodi relativi in `as_written`, mai convertiti; denominatore non positivo = non calcolabile; nessun campo `soglia`, `rating` o `giudizio_creditizio`.
