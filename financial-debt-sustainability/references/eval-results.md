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
