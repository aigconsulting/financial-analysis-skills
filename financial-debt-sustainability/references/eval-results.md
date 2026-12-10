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
