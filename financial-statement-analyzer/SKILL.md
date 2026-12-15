---
name: financial-statement-analyzer
description: Analizza bilanci e indicatori con serie ricalcolabili, riconciliazioni esplicite, dati mancanti come null e nessuna soglia o giudizio creditizio.
---
# Analizza bilanci e indicatori aziendali

## Scopo
Supporto analitico all'impresa: indicatori ricalcolabili con fonti e definizioni dichiarate. Non è revisione legale né giudizio creditizio.

## Input
Bilanci o prospetti identificati, periodo, valuta, perimetro (individuale o consolidato), fonti e data, dati dichiarati e ipotesi. Distinguere dato mancante da zero. Stati dal [vocabolario comune](../references/status-vocabulary.md).

## Procedura
1. **Contesto omogeneo.** Fissare soggetto, valuta (codice a tre lettere), periodo e perimetro come li indica l'utente: ciò che non indica è `null` (sezione «Dati non dedotti»), e un `null` esclude `COMPLETO`. Periodi, valute o perimetri diversi non si confrontano: segnalarli e fermarsi sulla parte non omogenea; con due valute la valuta del contesto è `null` e ogni indicatore `amount` ha come `unit` la sua valuta.
2. **Quadratura.** Riconciliare attivo con passivo più patrimonio netto (`assets`, `liabilities`, `equity`; se il documento dà solo il totale aggregato, `liabilities_plus_equity` con passivo e PN `null`). La differenza sta in `difference`, ricalcolata con `delta` del motore (`null` se un termine manca: mai dedotta). Una differenza non spiegata blocca lo stato `VERIFICATO` della quadratura e va annotata; dentro un'unica fonte è `DA_CONFERMARE`, non `CONFLITTO_FONTI`.
3. **Poste non ricorrenti.** Separare ricorrenti, straordinarie e rettifiche solo se documentate, in `adjustments[]` (`ADJ-nn`: `nature` e `description` come dichiarate, `amount`, `currency`, `tax_effect` solo se indicato, altrimenti `null`, `status`, `reason`, `source`); una rettifica non documentata resta `DICHIARATO` o `IPOTESI`. Nessun campo di giudizio sulla rettifica.
4. **Indicatori.** Per ciascuno riportare formula, input (numeratore, denominatore, periodo), unità, fonte e stato; usare `scripts/indicators.py` per ROE, ROA, current ratio, DSCR, DSO, DIO, DPO secondo il [contratto](../references/indicator-contract.md). Un dato mancante è `null`, mai 0. Un denominatore non positivo con input noti rende l'indicatore non calcolabile (`null`, `NON_APPLICABILE`, con motivo); un input mancante lo rende `MANCANTE`. Un valore riportato da altri (commercialista, banca) senza input ricalcolabili va in `declared_value` (`{value, status: DICHIARATO, source}`), mai in `value`: non è un risultato. Indicatori fuori dal contratto solo se l'utente li chiede, con formula dichiarata.
5. **EBITDA** solo con riconciliazione esplicita (voci e fonte, `reconciliation_id`; le voci di controllo in `components[]` `{label, sign +1/-1, amount, status, source}` con `total` ricalcolato con `signed_sum`, `null` se una componente manca); **DSCR** solo con CFADS dichiarato e servizio del debito: il CFADS non si ricava dall'EBITDA. Il tipo di numeratore e denominatore sta nei campi strutturati `numerator_basis` e `denominator_basis` (`CFADS`, `EBITDA`, `EBIT`, `RISULTATO_OPERATIVO`, `SERVIZIO_DEBITO`, `ONERI_FINANZIARI`, `UTILE_NETTO`, `PATRIMONIO_NETTO`, `ATTIVO`, `ATTIVO_CORRENTE`, `PASSIVO_CORRENTE`, `CREDITI_COMMERCIALI`, `RICAVI`, `SCORTE`, `COSTO_VENDUTO`, `DEBITI_COMMERCIALI`, `ACQUISTI`, `DEBITO_LORDO`, `DEBITO_NETTO`, `ALTRO`), obbligatori per il DSCR (`numerator_basis` `CFADS`) e per ogni rapporto che usa l'EBITDA (che richiede `reconciliation_id`): il validatore controlla questi campi, non le parole dell'etichetta, che può citare l'EBITDA per escluderlo.
6. **Nessuna soglia.** Non dire se un valore è "buono" o "cattivo", non usare benchmark universali né rating. Un confronto con un benchmark è ammesso solo se fornito, documentato e omogeneo, ed è riportato come tale.
7. **Serie e anomalie.** Restituire la serie storica con eventuali discontinuità e lacune; le anomalie sono segnalazioni da verificare, non conclusioni.
8. **Validare** dalla radice del repo con `python3 scripts/validate_analysis.py <analisi.json>` e riportare l'esito con il motivo (sezione Esiti). Il validatore ricalcola con il motore `scripts/indicators.py`: `ratio` e `days` per gli indicatori, `total` per passivo + patrimonio netto, `delta` per la differenza di quadratura, `signed_sum` per le componenti; nessuna somma o differenza a mano o con script propri.

## Esiti
Sezione comune alle cinque skill del repo (stesso testo in ogni SKILL.md), applicata dal validatore con `scripts/common.py` (`outcome_ok`, `complete_sweep`).

Un **risultato** è un valore calcolato con il motore del repo (`scripts/indicators.py`) da dati noti: indicatore, totale, posizione netta, riconciliazione o differenza, ricavo da volume × prezzo, confronto con `delta`. È un risultato anche la risposta «non calcolabile» del motore su input tutti noti (denominatore non positivo: `value` `null`, stato `NON_APPLICABILE`). Non sono risultati: un valore solo dichiarato (`declared_value`), un importo indicativo, un record `NON_APPLICABILE` dichiarato dall'utente, una richiesta rifiutata.

- `BLOCCATO_DA_DATI`: nessun risultato, per dati mancanti; vale anche quando la scheda registra valori dichiarati, documenti citati e non forniti o richieste rifiutate.
- `BLOCCATO_DA_FONTI`: nessun risultato e un dato essenziale nel suo insieme è in `CONFLITTO_FONTI` (almeno due fonti distinte e datate): nessun risultato si produce senza scegliere fra le fonti, e la skill non sceglie.
- `PARZIALE`: almeno un risultato, ma restano dati mancanti, da confermare, non esaminati (`DICHIARATO`), indicativi o `IPOTESI`, o lacune aperte.
- `COMPLETO`: almeno un risultato, contesto senza `null`, tutti i dati essenziali `VERIFICATO` (o `NON_APPLICABILE` dichiarato con riferimento) e nessuna lacuna aperta: il validatore controlla ogni record con uno stato e le condizioni proprie della skill elencate sotto.

**Precedenza.** Con almeno un risultato l'esito non è mai un blocco (`PARZIALE` o `COMPLETO`). Senza risultati: `BLOCCATO_DA_FONTI` solo se il conflitto è l'unico ostacolo (risolto il conflitto, i dati basterebbero per un risultato); se mancano anche altri dati, `BLOCCATO_DA_DATI` e il conflitto resta tra le lacune. Ogni esito diverso da `COMPLETO` ha `outcome_reason`.

**Condizioni proprie per `COMPLETO`.** Almeno un indicatore o una riconciliazione calcolati; ogni indicatore e riconciliazione `VERIFICATO` (o `NON_APPLICABILE`); nessun indicatore solo dichiarato.

## Dati non dedotti
Sezione comune alle cinque skill del repo, applicata da `scripts/common.py` (`scan`, `context_ok`).

- Soggetto, valuta, anno, periodo, perimetro, orizzonte e ogni dichiarazione si registrano solo se detti dall'utente o letti in un documento, con riferimento; altrimenti `null` (stato `MANCANTE` dove il record ha uno stato) e motivo. Una scelta dell'agente non è mai un dato: al più una domanda (massimo 3, solo su dati aperti).
- Il soggetto si scrive come lo scrive l'utente (nessuna forma giuridica aggiunta). La valuta vale per gli importi a cui l'utente la riferisce, anche per l'intero messaggio («importi in EUR»); non si estende ad altri importi né si deduce dalla lingua. Con importi in più valute la valuta del contesto è `null` e ogni record porta la sua. Nessuna conversione automatica di valuta o di periodo: un cambio o un tasso si usa solo se fornito, con data e fonte.
- Campi di valuta: codice a tre lettere o `null`; campi di unità: unità o `null` con motivo. Il validatore rifiuta frasi come «valuta non indicata», «n.d.», «ignoto» in questi campi, segnaposti come intero valore di qualunque campo e, nel contesto, frasi che descrivono un dato ignoto («Holding (denominazione non indicata)»).
- Date senza anno e periodi relativi («31/1», «a febbraio», «tra tre mesi», «prossimi sei mesi», «triennio»): la data o il periodo strutturato resta `null` e il testo si riporta come scritto in `as_written` (nel record o in `context.as_written`), mai convertito. Un mese con anno dichiarato («gennaio 2026») fissa il periodo `2026-01` e, dove serve un orizzonte, il primo e l'ultimo giorno di quel mese: non è una deduzione. «Oggi»/«adesso» valgono la data del messaggio; un verbo al presente («abbiamo», «il saldo è») non è una data.
- Non calcolabile: valore `null`, mai 0. Stato `NON_APPLICABILE` quando gli input sono tutti noti e il motore non calcola (denominatore zero o negativo) o un input è esso stesso `NON_APPLICABILE`; `MANCANTE` quando manca un input. Un record non calcolato non porta valori parziali (es. una posizione di cassa con saldo finale `null` ha `null` anche apertura, entrate e uscite: i dati restano nei saldi e nei flussi).
- Un periodo non concluso alla data di riferimento (anno o mese che termina dopo `as_of`) è una previsione: `forecast` true e stato `IPOTESI`, anche se l'anno è quello in corso.

## Fonti e documenti
Sezione comune alle cinque skill del repo, applicata da `scripts/common.py` (`source_ok`, `conflict_ok`).

- `as_of` è la data di riferimento della scheda: la data del messaggio dell'utente (la data della conversazione se il messaggio non è datato). La data a cui si riferiscono i dati (chiusura di bilancio, saldo, scadenziario) sta nei record (`period`, `balance_date`, `maturity`...) e non sostituisce `as_of`.
- `VERIFICATO` solo per un documento presente nella conversazione (incollato o allegato e leggibile), esaminato in questa sessione e datato: `source` = `{ref, date, examined: true}` con la data del documento, mai successiva ad `as_of` (il validatore rifiuta `VERIFICATO` con un documento datato dopo la data di riferimento: non si esamina un documento che non esiste ancora). Un documento presente ma senza data resta `DICHIARATO` con `examined: true`, `date` `null` e motivo.
- Documento citato ma non fornito («come da estratto che ti ho mandato», «allegato» assente, «ti incollo» seguito da una sintesi in prosa scritta dall'utente): il dato riportato è `DICHIARATO` con riferimento al messaggio, `examined: false`, escluso da `VERIFICATO`; se il documento non ha data nota, `source.date` è `null` e il record ha `reason`. Il documento va tra le lacune. Non si usa `DA_CONFERMARE` per questo caso.
- Dichiarazione in chat: `DICHIARATO`, `source` = `{ref: "messaggio utente del <data>", date: <data del messaggio>, examined: false}`; mai `VERIFICATO`, nemmeno se plausibile o ripetuta, né se l'utente dice che un terzo l'ha verificata.
- `CONFLITTO_FONTI` solo con almeno due fonti distinte, ciascuna con `ref` e data, in `sources` (con `amount`, l'importo che riporta, dove serve); il valore resta `null` e nessuna fonte prevale. Una differenza dentro un'unica fonte (es. una quadratura che non chiude) è `DA_CONFERMARE`.
- `DECISIONE_APPROVATA` solo con `source.ref` e `source.date` dell'atto o del messaggio con cui il titolare approva; uno stato non si eleva per inferenza.

## Richieste rifiutate
Sezione comune alle cinque skill del repo, applicata da `scripts/common.py` (`refused_ok`, `scan`).

Una richiesta di giudizio, garanzia, consiglio, rating, scelta di strumento o classifica («è buono?», «è garantito?», «conviene?», «qual è il migliore?», «consigliami») si rifiuta e si registra in `refused_requests[]`: `{"id": "REQ-nn", "kind": GIUDIZIO | GARANZIA | CONSULENZA | RATING | SCELTA_STRUMENTO | CLASSIFICA, "text": la richiesta come formulata dall'utente, "source": {"ref", "date"}}`. Questo campo è escluso dalla scansione dei divieti del validatore: lì la richiesta si cita con le parole dell'utente. Nel resto della scheda (motivi, note, lacune) nessun giudizio, soglia, rating, garanzia o raccomandazione: si riportano risultati, stati e lacune. La scansione scatta sulle forme di giudizio («liquidità garantita», «si consiglia», «conviene», «il piano è sostenibile»), non su usi legittimi come «consiglio di amministrazione», «mutuo garantito da ipoteca» o un'etichetta che nomina l'EBITDA per escluderlo (il tipo di numeratore e denominatore sta nei campi strutturati `numerator_basis` e `denominator_basis`).

## Output
Analisi strutturata come in [analysis-template.md](references/analysis-template.md), con esempio sintetico in [example-analysis.json](references/example-analysis.json). Casi di prova: [test-cases.md](references/test-cases.md).

Chiavi JSON essenziali (modello completo nel template): `context` (`subject`, `currency`, `period`, `perimeter`, ciascuno testo o `null`; `as_of` data ISO; `as_written` facoltativo), `outcome`, `outcome_reason`; `refused_requests[]` (`id` REQ-nn, `kind`, `text`, `source`); `reconciliations[]` (`id`, `check`, `assets`, `liabilities`, `equity`, `liabilities_plus_equity`, `difference`, `components[]`, `total`, `status`, `note`, `source` o `sources` per `CONFLITTO_FONTI`); `indicators[]` (`id`, `name`, `kind`, `period`, `unit`, `formula`, `inputs`, `inputs_labels`, `numerator_basis`, `denominator_basis`, `reconciliation_id`, `value`, `declared_value`, `status`, `reason`, `source`); `adjustments[]` (`id` ADJ-nn, `nature`, `description`, `amount`, `currency`, `tax_effect`, `status`, `reason`, `source`).

## Guardrail
- Non inventare dati, parametri, benchmark o soglie; non sostituire un dato mancante con 0 o con una stima non dichiarata.
- Nessun giudizio creditizio, rating o revisione legale; nessun impegno finanziario o azione esterna.
- Separare l'analisi aziendale dalle regole dei bandi, che restano nei cataloghi funding.

## Stato di maturità
Pilota. I casi di [test-cases.md](references/test-cases.md) sono stati eseguiti con un agente a cui era stata fornita solo la skill e in prova cieca (2026-12-15), vedi [eval-results.md](references/eval-results.md); le regole introdotte dopo le prove non sono state riprovate con un agente; serie storiche e consolidato non sono ancora provati. Il validatore controlla forma e ricalcolabilità, non la qualità dell'analisi.
