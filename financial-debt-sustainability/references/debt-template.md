# Modello di output: sostenibilità del debito

Documento JSON validabile dalla radice del repo con `python3 scripts/validate_debt.py <file>` (vedi `example-debt.json`). Da affiancare in prosa:

1. **Contesto**: soggetto, valuta, periodo, perimetro (ciascuno testo o `null` se l'utente non lo indica: mai segnaposti né valori dedotti; un `null` esclude `COMPLETO`), data di riferimento.
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI`, con `outcome_reason` se non `COMPLETO`; `COMPLETO` non è ammesso con perimetro ignoto.
3. **Scadenziario** (`debts`): ID `DEB-nn`, `creditor` (nome o `null` con motivo), `currency` (valuta dello strumento o `null`), capitale residuo, tasso, scadenza `maturity` (data ISO o `null`), `term_years` (durata in anni, numero positivo o `null`; non va in `maturity`) (ciascuno numero/data o `null`), `indicative` (opzionale: campi dati a voce, stato `DICHIARATO`/`IPOTESI`/`DA_CONFERMARE`), stato, fonte, motivo se ci sono `null` o valuta diversa dal contesto.
4. **Covenant** (`covenants`): ID `COV-nn`, testo, `contract_limit` (limite contrattuale o `null`), stato, fonte.
5. **Riconciliazioni** (`reconciliations`): ad es. EBITDA; ID `REC-nn`, controllo, stato, nota.
6. **Indicatori** (`indicators`): ID `IND-nn`, nome (DSCR, copertura interessi, leva, EBITDA...), tipo (`ratio`, `amount`), periodo, unità, formula, `inputs` (numeratore/denominatore) con `inputs_labels` e i tipi strutturati `numerator_basis`/`denominator_basis` (`CFADS`, `EBITDA`, `EBIT`, `ONERI_FINANZIARI`, `SERVIZIO_DEBITO`, `DEBITO_LORDO`, `DEBITO_NETTO`, `ALTRO`), valore, `declared_value` (opzionale: `{value, status: DICHIARATO, source}` per un valore dichiarato non ricalcolabile, mai in `value`), stato, fonte (`ref`, `date`, `examined`), motivo se non calcolabile.
7. **Lacune e verifiche pendenti** (`gaps`): rifinanziamenti, concentrazioni, dati richiesti, con il dato che chiuderebbe ciascuna lacuna.

Stati ammessi: VERIFICATO, DICHIARATO, DA_CONFERMARE, NON_VERIFICABILE, CONFLITTO_FONTI, IPOTESI, PROPOSTA, DECISIONE_APPROVATA, MANCANTE, NON_APPLICABILE.

Regole di forma: dato mancante `null` (mai 0 né segnaposto); denominatore non positivo = non calcolabile; `VERIFICATO` solo con fonte `examined: true` e datata; `DICHIARATO` con `source.ref`; DSCR con `numerator_basis` `CFADS`; EBITDA (nome o base) con `reconciliation_id` verso un `REC-nn`, anche `MANCANTE`; `COMPLETO` solo con perimetro noto, debiti `VERIFICATO` nella valuta del contesto, senza importi indicativi, covenant confermati con limite, nessuna lacuna o riconciliazione aperta; nessun campo `soglia`, `rating`, `giudizio_creditizio`, `merito_creditizio`, `ammissibilita_credito`.
