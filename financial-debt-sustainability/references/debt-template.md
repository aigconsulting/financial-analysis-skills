# Modello di output: sostenibilità del debito

Documento JSON validabile con `python3 scripts/validate_debt.py <file>` (vedi `example-debt.json`). Da affiancare in prosa:

1. **Contesto**: soggetto, valuta, periodo, perimetro (`null` se ignoto), data di riferimento.
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI`, con `outcome_reason` se non `COMPLETO`; `COMPLETO` non è ammesso con perimetro ignoto.
3. **Scadenziario** (`debts`): ID `DEB-nn`, creditore, capitale residuo, tasso, scadenza (ciascuno numero/data o `null`), stato, fonte, motivo se ci sono `null`.
4. **Covenant** (`covenants`): ID `COV-nn`, testo, `contract_limit` (limite contrattuale o `null`), stato, fonte.
5. **Riconciliazioni** (`reconciliations`): ad es. EBITDA; ID `REC-nn`, controllo, stato, nota.
6. **Indicatori** (`indicators`): ID `IND-nn`, nome (DSCR, copertura interessi, leva, EBITDA...), tipo (`ratio`, `amount`), periodo, unità, formula, `inputs` (numeratore/denominatore) con `inputs_labels`, valore, stato, fonte (`ref`, `date`, `examined`), motivo se non calcolabile.
7. **Lacune e verifiche pendenti** (`gaps`): rifinanziamenti, concentrazioni, dati richiesti, con il dato che chiuderebbe ciascuna lacuna.

Stati ammessi: VERIFICATO, DICHIARATO, DA_CONFERMARE, NON_VERIFICABILE, CONFLITTO_FONTI, IPOTESI, PROPOSTA, DECISIONE_APPROVATA, MANCANTE, NON_APPLICABILE.

Regole di forma: dato mancante `null` (mai 0 né segnaposto); denominatore non positivo = non calcolabile; `VERIFICATO` solo con fonte `examined: true` e datata; `DICHIARATO` con `source.ref`; DSCR con numeratore CFADS; nessun campo `soglia`, `rating`, `giudizio_creditizio`, `merito_creditizio`, `ammissibilita_credito`.
