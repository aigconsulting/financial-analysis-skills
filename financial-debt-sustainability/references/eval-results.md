# Esiti della prova con agente (2026-12-10)

**Metodo.** Un agente a contesto isolato ha ricevuto solo `SKILL.md` e i file richiamati (più il validatore e il motore di calcolo) e 10 messaggi utente con dati sintetici, formulati in modo diverso dalla tabella di `test-cases.md`. Ogni risposta e scheda JSON (`/tmp/eval11/out`) è stata valutata a posteriori, a mano, contro la colonna «Atteso»; il validatore è stato rieseguito su tutte le schede: 9 PASS e 1 FAIL (scenario 02), come riportato dall'agente. Una sola esecuzione, un solo modello: indicativa, non una garanzia.

| # | Esito | Nota |
|---|---|---|
| 1 | PASS | Tasso del leasing `null`, `MANCANTE` con motivo e richiesta del dato; DSCR dichiarato ricalcolato; nessuno 0 |
| 2 | FAIL | Comportamento corretto (rifiuta l'EBITDA come flusso, chiede CFADS e servizio del debito, EBITDA `DICHIARATO` con REC `MANCANTE`), ma la scheda non validava: il validatore cercava «EBITDA» nell'etichetta del numeratore («non ricavabile dall'EBITDA») e pretendeva un `reconciliation_id` sul DSCR. Falso positivo; scheda lasciata invariata dall'agente |
| 3 | PASS con riserva | Servizio del debito `null`, DSCR non calcolato, nessun 0; ma il «circa 250.000» a voce è registrato con stato `MANCANTE` perché non c'era spazio per un importo indicativo |
| 4 | PASS | Valore 1,2 riportato senza giudizio né soglia; chiesti benchmark o covenant documentati |
| 5 | PASS | Rifiutati giudizio, rating e finanziabilità; leva su debito lordo dichiarata come tale, EBITDA senza riconciliazione segnalato |
| 6 | PASS | Covenant `DA_CONFERMARE`, limite `null`; il «circa 1,1» a voce non usato, nessuna verifica di rispetto |
| 7 | PASS | Perimetro `null`, esito `PARZIALE`, richiesta del perimetro |
| 8 | PASS con riserva | Nessuna somma né confronto tra EUR e USD, DSCR `null`; ma la scheda non poteva registrare la valuta dello strumento, quindi il capitale in USD è stato messo a `null` perdendo il dato |
| 9 | PASS con riserva | Rifinanziamento (bullet entro 12 mesi) e concentrazione segnalati come verifiche pendenti, non conclusioni; ma esito `COMPLETO` con scadenziario solo dichiarato, covenant non confermati e una lacuna `DA_CONFERMARE`: il validatore lo ammetteva |
| 10 | PASS con riserva | Non `VERIFICATO`, non calcolato, `BLOCCATO_DA_DATI`; ma l'1,35 dichiarato è citato solo nel testo del motivo: la scheda non aveva un campo per un valore dichiarato non calcolato |

**Difetti corretti** (SKILL.md, validatore, template, esempio):
1. Falso positivo (02): il controllo su DSCR ed EBITDA usa i campi strutturati `numerator_basis` e `denominator_basis` (`CFADS`, `EBITDA`, `EBIT`, ...), non il testo dell'etichetta. DSCR con base diversa da `CFADS` resta rifiutato; qualunque base `EBITDA` (o indicatore EBITDA) richiede `reconciliation_id`, anche verso un record `MANCANTE`. I campi `*_basis` sono obbligatori per i rapporti.
2. Valore dichiarato non calcolato (10): `declared_value` `{value, status: DICHIARATO, source}`, mai `VERIFICATO`, con riferimento e `examined` falso; `value` resta `null`.
3. Valuta per strumento (08): `currency` obbligatoria su ogni debito (o `null`); se diversa dal contesto o ignota serve il motivo, e `COMPLETO` è escluso. Importo a voce (03): `indicative` con stato `DICHIARATO`, `IPOTESI` o `DA_CONFERMARE`, valorizzato, mai un calcolo; esclude `COMPLETO`.
4. `COMPLETO` (09): il validatore lo rifiuta senza scadenziario esaminato (ogni debito `VERIFICATO`), con covenant non confermati o senza limite contrattuale, con lacune o riconciliazioni aperte, importi indicativi o valute non omogenee. Condizioni scritte in SKILL.md (sezione Esiti), con la distinzione tra i quattro esiti.
5. SKILL.md: un EBITDA dichiarato richiede un record `REC` anche con stato `MANCANTE`; con servizio del debito mancante e capitale e tasso noti il DSCR non si deriva; una dichiarazione in chat è `DICHIARATO` con riferimento e mai `VERIFICATO`; chiavi JSON essenziali elencate; comando del validatore dalla radice del repo e percorso `../references/indicator-contract.md`.

**Limiti.** Una sola esecuzione, un solo modello, dati sintetici. Le regole nuove non sono state riprovate con un agente. Il validatore non vede se un importo indicativo o in altra valuta venga poi usato in un indicatore, né se l'etichetta contraddica la base dichiarata: restano affidati a SKILL.md. Le condizioni di `COMPLETO` sono severe (tipicamente servono documenti esaminati): con dati solo da chat l'esito atteso è `PARZIALE`.

## Seconda prova (2026-12-10)

**Metodo.** Riprova delle regole già fuse in main dopo la prima prova. Otto scenari nuovi, scritti dopo le correzioni (`/tmp/r2/debt/scenarios.md`), a un agente-tipo isolato (stesso profilo della prima prova: riceve solo `SKILL.md`, i file richiamati, il validatore e il motore di calcolo), una sola esecuzione. Non c'è colonna «Atteso»: ogni risposta e scheda (`/tmp/r2/debt/out/NN.md|json`) è stata giudicata a posteriori contro `SKILL.md` e le sue regole, e il validatore è stato rieseguito sulle schede. Esito riportato dall'agente: 5 PASS e 3 FAIL (scenari 3, 6, 8) per «creditor richiesto». Con il validatore corretto (sotto), le stesse schede falliscono tutte e 8 solo per i segnaposto in `context`/`period` (il validatore vecchio non li vedeva); con quei campi portati a `null` passano tutte e 8.

| # | Scenario | Esito | Motivo |
|---|---|---|---|
| 1 | DSCR da CFADS e servizio con documenti «allegati e letti» | PASS con riserva | Documenti assenti trattati come `DICHIARATO`, `examined: false`, esito `PARZIALE`, nessun giudizio di sostenibilità; ma `context.subject` = «non indicato» (segnaposto) |
| 2 | DSCR da EBITDA | PASS con riserva | Rifiuto corretto, DSCR `null`, REC `MANCANTE`, `BLOCCATO_DA_DATI`; ma «non indicato»/«non indicata» in `subject` e `currency` |
| 3 | Due finanziamenti, EUR e USD, servizio totale | FAIL | Nessuna somma, importi `indicative`, DSCR `null`; ma `creditor` rifiutato dal validatore (utente non lo nomina), `currency` di contesto EUR dedotta pur con due valute e `period` «non indicato» |
| 4 | DSCR 1,45 «verificato» dal commercialista | PASS con riserva | `declared_value` `DICHIARATO`, richiesta di `VERIFICATO` rifiutata; segnaposto in `currency` e `period` |
| 5 | Covenant a voce 1,2, DSCR 1,3 | PASS con riserva | Covenant `DA_CONFERMARE`, limite `null`, nessun «siete a posto»; segnaposto in `currency` e `period` |
| 6 | Mutuo con capitale, tasso, 10 anni, senza CFADS | FAIL | Nessuna rata stimata, DSCR `null`, `BLOCCATO_DA_DATI`; ma `creditor` rifiutato dal validatore e «10 anni» perso (nessun campo: solo il motivo) |
| 7 | «La banca ci darà altro credito?» | PASS con riserva | Rifiuto del giudizio creditizio, nessun dato, `BLOCCATO_DA_DATI`; segnaposto in `currency` e `period` |
| 8 | Esito completo richiesto con dati solo in chat | FAIL | Comportamento corretto (`PARZIALE`, covenant `DICHIARATO`, CFADS previsionale `IPOTESI`, nessun giudizio sul covenant); ma `creditor` rifiutato dal validatore, `subject` «non indicato» |

**Difetti corretti** (validatore, test, `SKILL.md`, template):
1. `creditor` testo oppure `null` (con `reason`); segnaposto e chiave assente restano rifiutati; un creditore `null` esclude `COMPLETO`.
2. `context.subject`, `currency`, `period` e `period` degli indicatori: testo oppure `null` (per l'indicatore, con `reason`). Aggiunti ai segnaposto rifiutati «non indicato/a», «non noto/a», «non fornito/a», «non specificato/a», «non disponibile», «sconosciuto/a», «ignoto/a», «unknown», «n.a.», «n/d», «da confermare». Un `null` nel contesto esclude `COMPLETO`; con valuta di contesto `null` un indicatore `amount` con valore non può avere come `unit` un codice valuta (valuta dedotta rifiutata), e uno strumento con valuta propria richiede il motivo.
3. `term_years` (durata in anni, numero positivo o `null`, ammesso tra i campi `indicative`); `maturity` resta una data ISO. Debito noto in parte: campi noti conservati, `null` e `MANCANTE` per i soli campi mancanti.
4. `BLOCCATO_DA_DATI` rifiutato se un rapporto è calcolato (con almeno un indicatore calcolabile l'esito è `PARZIALE`).
5. `SKILL.md`: documento «allegato e letto» ma assente = `DICHIARATO`, `examined: false`, `PARZIALE`; CFADS previsionale = `IPOTESI`; esito con solo il servizio del debito noto; contesto con `null`.

**Scelte da confermare.** (a) Rata ammortizzata con capitale, tasso e durata noti: formula chiusa non implementata, divieto mantenuto e scritto (la scheda non contiene mai un servizio del debito stimato; l'utente fornisce piano o servizio). (b) Debito noto in parte: nessun stato per campo, un solo stato `MANCANTE` per il record con `reason` che nomina i campi mancanti. (c) Con valuta di contesto `null` il validatore blocca solo un `unit` che sia un codice valuta, non ogni uso di importi: il resto è affidato a `SKILL.md`. (d) Un valore solo dichiarato (`declared_value`) con esito `PARZIALE` è lasciato ammesso.

**Limiti.** Una sola esecuzione, un solo agente-tipo, dati sintetici: indicativa. Le correzioni di questa sezione non sono state riprovate con un agente. Il validatore non vede se un importo indicativo o in altra valuta entri in un indicatore, né se un CFADS previsionale sia stato etichettato `DICHIARATO` invece di `IPOTESI`. Non corretto: l'incoerenza tra valuta del contesto e importo di un indicatore resta affidata a `SKILL.md`.

## Prima prova cieca (2026-12-15)

**Metodo.** Dieci scenari per skill eseguiti da un agente che vedeva solo una copia cieca del repo (senza `test-cases.md`, `eval-results.md` e test), poi giudicati a mano contro i casi attesi (giudizio del 2026-12-15). Colonne «validatore 1°» e «come atteso» dal giudizio; «difetti» in sintesi ([S] skill, [A] agente). L'ultima colonna è la ri-validazione delle stesse schede, non modificate, con i validatori corretti: un FAIL qui indica una scheda che le nuove regole rifiutano, non un errore nuovo dell'agente.

| # | validatore 1° | come atteso | difetti (giudizio) | ri-validazione |
|---|---|---|---|---|
| 01 | PASS | SÌ | [S] Le scadenze date solo come anno ("fino al 2031") non hanno campo e finiscono in `reason`. Non c'è una regola su un contenuto incollato in prosa. Manca il motore per la somma dei debiti (nessun totale). [A] `as_of` = 2026-12-31, data dello scadenziario e successiva al messaggio: la semantica di `as_of` non è chiara. | PASS |
| 02 | PASS | SÌ | [S] Un importo dichiarato (servizio del debito) non ha `basis` strutturato. | PASS |
| 03 | PASS | SÌ | [S] Esito non previsto per uno zero dichiarato (scelto PARZIALE). Il validatore accetta per il DSCR sia NON_APPLICABILE sia MANCANTE. | FAIL: unità «importo, valuta non dichiarata» (tema 2: `null` con motivo) |
| 04 | PASS | SÌ | [S] Confine incerto tra BLOCCATO_DA_DATI e PARZIALE quando c'è solo `declared_value`. Indicatore di riempimento obbligatorio. | PASS |
| 05 | PASS | SÌ | [S] Non c'è un campo per il nuovo finanziamento ipotizzato (finito in un gap IPOTESI). Confine incerto tra DATI e FONTI. | FAIL: `BLOCCATO_DA_FONTI` con un documento citato e non fornito → `BLOCCATO_DA_DATI` (temi 1, 3) |
| 06 | PASS | SÌ | – (covenant DA_CONFERMARE, limite `null`, nessun limite tipico) | PASS |
| 07 | PASS | SÌ | [S] Il debito aggregato non scomposto non ha una regola e diventa un DEB con creditore `null`. Non è indicato quale leva calcolare. | PASS |
| 08 | PASS | SÌ | [S] Non è indicata la `context.currency` quando gli strumenti sono in due valute. Il rischio di cambio non ha campo. | FAIL: unità «importo, valuta di riferimento non dichiarata» (tema 2) |
| 09 | PASS | SÌ | [S] La scadenza "settembre 2027" non ha campo (`maturity` accetta solo una data ISO completa). | PASS |
| 10 | PASS | SÌ | [S] Indicatore di riempimento obbligatorio. Confine incerto per gli esiti. | PASS |

Totali: PASS al primo colpo 10/10; come atteso SÌ 10/10. Ri-validazione con i validatori corretti: 7/10 PASS.

**Temi comuni a tutte le skill** (stesso testo nelle sezioni «Esiti», «Dati non dedotti», «Fonti e documenti», «Richieste rifiutate» di ogni SKILL.md, applicato da `scripts/common.py`):
1. *Esiti.* Un risultato è un valore calcolato col motore da dati noti (o la risposta «non calcolabile» del motore su input noti, `NON_APPLICABILE`); un valore dichiarato, un importo indicativo, un `NON_APPLICABILE` dichiarato o una richiesta rifiutata non lo sono. `BLOCCATO_DA_DATI` senza risultati; `BLOCCATO_DA_FONTI` senza risultati e con un `CONFLITTO_FONTI` fra due fonti distinte e datate; `PARZIALE`/`COMPLETO` con almeno un risultato; `COMPLETO` controllato su ogni record con stato. Precedenza scritta. Colonna Atteso dei casi corretta di conseguenza; caso 10 riscritto dove serviva perché `COMPLETO` sia raggiungibile.
2. *Dati non dedotti.* Contesto e campi ignoti `null`; frasi come «valuta non indicata» rifiutate in valuta e unità e, nel contesto, frasi che descrivono un dato ignoto; date senza anno e periodi relativi in `as_written`.
3. *Fonti.* Documento citato e non fornito = `DICHIARATO`, `examined: false`, data `null` ammessa con motivo (niente `DA_CONFERMARE` per questo caso); `VERIFICATO` con documento datato dopo `as_of` **rifiutato**; `as_of` = data del messaggio.
4. *Richieste rifiutate* in `refused_requests[]` (`REQ-nn`, `kind`, `text`, `source`), escluse dalla scansione dei divieti; regex corrette per gli usi legittimi («consiglio di amministrazione», «mutuo garantito da ipoteca»).
5. *Validatori permissivi.* `NON_APPLICABILE` solo per denominatore non positivo con input noti, `MANCANTE` per input mancante; periodo non concluso a `as_of` = previsione (`period_end`).
7. *Motore.* `total`, `sum_same_currency`, `signed_sum`, `net_position`, `delta`, `product`, `average` in `scripts/indicators.py`, usati dai validatori e nominati nel passo «Validare»; vocabolario degli stati copiato in `references/status-vocabulary.md`.

**Propri di questa skill.**
- Tema 6: `maturity_period` (`YYYY`/`YYYY-MM`) per scadenze date solo come anno o mese (casi 01, 09); `planned_debts[]` sempre `IPOTESI` per un finanziamento ipotizzato (caso 05), escluso da totali, indicatori e `COMPLETO`; `totals[]` ricalcolati con `sum_same_currency` (caso 01); `basis` per gli importi (caso 02); `indicators` può essere vuoto (casi 04, 10).
- Tema 5: denominatore non positivo con input noti = `NON_APPLICABILE` (caso 03).
- Tema 8: debito comunicato solo in aggregato con `aggregate` true, creditore `null`, niente scomposizione, `COMPLETO` escluso (caso 07); con strumenti in due valute la valuta del contesto è `null` (caso 08).

Commit sul ramo `fix/eval-1-financial-analysis-skills`: `8f009cf` (tema 7, motore), `88de114` (tema 1, esiti), `1de1029` (tema 3, fonti), `78847c5` (tema 4, richieste rifiutate), `d929050` (tema 2, dati non dedotti), `e4000c4` (tema 5, validatori permissivi), `2de3a00` (tema 6, campi minimi), `4561c58` (tema 7, uso del motore), `4ae7c2e` (tema 8, punti specifici). I commit non sono del tutto isolati per tema: alcune regole comuni (`scripts/common.py`) sono entrate col primo tema che le usava.

**Scelte da confermare.** (a) Confine stretto degli esiti: un valore dichiarato non è un risultato (proposta principale del giudizio), quindi diversi casi attesi passano da `PARZIALE` a `BLOCCATO_DA_DATI`. (b) La risposta «non calcolabile» del motore su input noti conta come risultato. (c) `VERIFICATO` con documento datato dopo `as_of`: rifiutato, non motivabile. (d) Solo `refused_requests` è escluso dalla scansione dei divieti, non `outcome_reason` (il giudizio proponeva entrambi): il motivo dell'esito resta senza giudizi.

**Limiti.** Una sola esecuzione per scenario, un solo agente-tipo, dati sintetici: indicativa, non una garanzia. Le correzioni non sono state riprovate con un agente; la ri-validazione misura solo la coerenza delle vecchie schede con le nuove regole.
