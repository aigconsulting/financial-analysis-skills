# Modello di output: scheda di gestione della liquidità

Documento JSON validabile dalla radice del repo con `python3 scripts/validate_cash.py <file>` (vedi `example-cash.json`). Da affiancare in prosa:

1. **Contesto** (`context`): soggetto, valuta (codice a tre lettere), periodo, perimetro (ciascuno testo o `null` se l'utente non lo indica: mai segnaposti né valori dedotti), `horizon` `{start, end}` (date ISO o `null`), `as_of` (data ISO). Un `null` esclude `COMPLETO`.
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI`, con `outcome_reason` se non `COMPLETO`.
3. **Saldi di cassa** (`balances`): `CAS-nn`, `account` (conto o cassa, o `null` con motivo), `currency` (o `null`), `amount` (può essere negativo, es. scoperto; `null` se non fornito), `balance_date` (data ISO o `null`, non successiva a `as_of`), `indicative` (opzionale, `["amount"]` per un importo a voce), stato, `source`, `reason`.
4. **Incassi e pagamenti attesi** (`flows`): `FLW-nn`, `direction` (`incasso` o `pagamento`), `category` (`CLIENTI`, `FORNITORI`, `FISCALE`, `PERSONALE`, `DEBITO`, `INVESTIMENTI`, `ALTRO`), `description`, `period` (etichetta del periodo o `null`), `currency`, `amount` (non negativo; il segno lo dà `direction`; `null` se non fornito), `due_date` (scadenza, data ISO entro l'orizzonte, o `null`), `forecast` (true per una previsione: stato `IPOTESI`), stato, `source`, `reason`.
5. **Posizione netta per periodo** (`positions`): `POS-nn`, `period`, `currency`, `opening_balance_id` oppure `opening_position_id` (origine del saldo iniziale, esattamente una), `flow_ids`, `opening`, `inflows`, `outflows`, `closing` = `opening + inflows - outflows`, stato (quello dell'input più debole), `reason` se `null`.
6. **Picco di fabbisogno** (`peak_need`, opzionale): `{value, status, reason}`; `value` = massimo tra 0 e l'opposto del saldo finale minimo, solo se tutte le posizioni sono calcolate e omogenee, altrimenti `null`.
7. **Riconciliazioni** (`reconciliations`): `REC-nn`, `check` (es. saldo dichiarato vs estratto conto), stato, `note`, `source` (o `sources` con almeno due fonti per `CONFLITTO_FONTI`).
8. **Lacune e verifiche pendenti** (`gaps`): `GAP-nn`, `item`, `closing_data` (il dato che chiuderebbe la lacuna), stato.

Fonte: `{"ref", "date", "examined"}`. Stati ammessi: VERIFICATO, DICHIARATO, DA_CONFERMARE, NON_VERIFICABILE, CONFLITTO_FONTI, IPOTESI, PROPOSTA, DECISIONE_APPROVATA, MANCANTE, NON_APPLICABILE.

Regole di forma: dato mancante `null` (mai 0 né segnaposto); la posizione netta si calcola solo con dati noti (importo non `null`, non indicativo, stato `VERIFICATO`/`DICHIARATO`/`IPOTESI`), nella valuta del contesto e nello stesso periodo; un gruppo di flussi non utilizzabile o assente rende `inflows`/`outflows` `null` (nessuno zero dedotto); una previsione è `IPOTESI` e rende `IPOTESI` la posizione; `VERIFICATO` solo con fonte `examined: true` e datata; `DICHIARATO` con `source.ref`; `CONFLITTO_FONTI` con importo `null` e almeno due fonti documentali distinte; `COMPLETO` solo con tutti i dati `VERIFICATI`; nessun campo `soglia`, `rating`, `garanzia`, `raccomandazione`, `consulenza`.
