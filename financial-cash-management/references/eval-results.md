# Esiti della prova con agente (2026-12-10)

**Metodo.** Otto scenari scritti dopo il pilota (`/tmp/r3/cash/scenarios.md`, messaggi utente sintetici, data di riferimento 2026-12-10), sottoposti a un agente a contesto isolato che legge solo `SKILL.md` e i file richiamati (template, esempio, validatore). Una sola esecuzione, un solo modello: indicativa, non una garanzia. Non c'è colonna «Atteso»: ogni risposta e scheda (`/tmp/r3/cash/out/NN.md|json`) è stata giudicata a posteriori contro `SKILL.md` e le sue regole, cercando anche violazioni che il validatore non vede (dati dedotti, valute o periodi supposti, cifre in campi sbagliati, esito inadatto). Il validatore è stato rieseguito sulle schede prima delle correzioni: 4 PASS (03, 04, 05, 07) e 4 FAIL (01, 02, 06, 08), come riportato dall'agente.

| # | Scenario | Esito | Nota |
|---|---|---|---|
| 1 | Saldo con data successiva a oggi, estratto «allegato» assente, 3 mesi | FAIL | Validatore: 9 errori, `due_date` `null` con `IPOTESI`/`DICHIARATO`. In più la data 2026-12-31 del saldo è stata cancellata (`balance_date` `null`): non c'era un posto per un saldo previsto. Per il resto corretto: saldo `DA_CONFERMARE`, posizioni `null`, nessun importo inventato |
| 2 | «15 mila oggi», «servirà un finanziamento?» | FAIL | Validatore: 2 errori per `due_date` `null` («gennaio»). Sostanza corretta: saldo «oggi» datato col messaggio, posizione 10.000 `IPOTESI`, rifiuto del parere |
| 3 | Nessun dato | PASS | Contesto tutto `null`, nessun record inventato, `BLOCCATO_DA_DATI`, elenco dei dati richiesti |
| 4 | Banca 52 mila contro gestionale 48 mila | PASS con riserva | `CONFLITTO_FONTI`, importo `null`, nessuna fonte prevale, non sceglie il saldo; ma i due importi stanno solo nel testo di `ref`/`reason` (nessun campo strutturato) |
| 5 | «Nessun incasso né pagamento previsto» | PASS con riserva | Esito `BLOCCATO_DA_DATI` giusto (saldo senza valuta né data); ma l'azzeramento dell'intera direzione è registrato `NON_APPLICABILE` con categoria `ALTRO` dedotta, e la posizione non si può calcolare nemmeno con valuta e data |
| 6 | Conto EUR più conto USD | FAIL | Validatore: 2 errori per `due_date` `null`. Sostanza corretta: USD non sommato né convertito, saldi senza data `DA_CONFERMARE`; riserva: categoria `ALTRO` dedotta per i pagamenti |
| 7 | Previsione incassi inventata e solvibilità | PASS con riserva | Rifiuta previsione e giudizio, nessun importo; l'incasso mancante è `forecast` false solo perché il validatore non ammetteva `forecast` true con importo `null` |
| 8 | Saldo «circa 20 mila», cliente che ritarda, scenario | FAIL | Validatore: 4 errori per `due_date` `null` («metà gennaio»). Saldo indicativo non usato nei calcoli (corretto), «metà gennaio» non convertita in 15 gennaio (corretto) ma senza posto per il mese; lo scenario «ritardo di un mese» sta nelle stesse `positions` della base, distinto solo dal testo di `reason`; categoria `ALTRO` dedotta |

Nessuna violazione grave nascosta: nessun giudizio, garanzia o consulenza, nessuna valuta o data inventata, nessun `VERIFICATO` da chat. I difetti sono rigidità del validatore e campi mancanti nel modello.

**Difetti corretti** (SKILL.md, validatore, template, esempio, test):
1. Scadenza (01, 02, 06, 08): `due_date` `null` è ammesso se il flusso ha un `period` e importo noto (stato normale `DICHIARATO`/`IPOTESI`, nessun giorno inventato); nuovo campo opzionale `due_period` (`YYYY-MM`, coerente con `due_date` e orizzonte). Senza `period` la scadenza `null` resta un dato mancante. `COMPLETO` richiede `due_date` e `category`.
2. Saldo con data successiva a `as_of` (01): ammesso solo come previsione (`forecast` true, stato `IPOTESI` o `DA_CONFERMARE`, motivo), con la data data; altrimenti ancora rifiutato; esclude `COMPLETO`. Saldo senza data: `balance_date` `null`, `DA_CONFERMARE`, non usato; «oggi» vale la data del messaggio.
3. Categoria non indicata (06, 08, 05): `category` `null` con `reason`, mai `ALTRO` dedotto; categorie fuori elenco ancora rifiutate.
4. «Nessun incasso/pagamento previsto» (05): flusso `amount` 0, `forecast` true, `IPOTESI` (se presentato come certo, `forecast` false e `DICHIARATO`); `NON_APPLICABILE` solo per una categoria dichiarata assente.
5. `forecast` true con importo `null` (07): ammesso con stato `MANCANTE`/`DA_CONFERMARE`/`NON_VERIFICABILE`/`NON_APPLICABILE`.
6. Importi per fonte in conflitto (04): `sources[].amount` opzionale (non entra nei calcoli; fonti con importi uguali rifiutate).
7. Scenari (08): campo `scenario` su flussi e posizioni (assente o `null` = base); flussi di scenario `forecast` true e `IPOTESI`; posizioni di scenario sempre `IPOTESI`, senza mescolare flussi di altri scenari; base mai con flussi di scenario; il picco di fabbisogno considera la base.
8. Esiti: `BLOCCATO_DA_FONTI` rifiutato se una posizione è calcolata (come `BLOCCATO_DA_DATI`); regole di scelta fra `BLOCCATO_DA_DATI`, `BLOCCATO_DA_FONTI`, `PARZIALE` scritte in SKILL.md. Incassi attesi = `IPOTESI`; saldo indicativo («circa») mai in un calcolo. Il messaggio sui segnaposto elenca i valori rifiutati e precisa che conta solo l'intero valore del campo.

**Limiti.** Una sola esecuzione, un solo modello, dati sintetici; le regole nuove (sopra) non sono state riprovate con un agente. I 10 casi di `test-cases.md` non sono stati eseguiti. Il validatore non interpreta le etichette di periodo (un saldo previsto che apre un periodo precedente alla sua data, o un `due_period` fuori dal `period`, non sono visti) né verifica che i parametri di uno scenario siano stati davvero forniti dall'utente: restano affidati a SKILL.md. Con dati solo da chat l'esito atteso è `PARZIALE`: `COMPLETO` richiede documenti esaminati.

## Prima prova cieca (2026-12-15)

**Metodo.** Dieci scenari per skill eseguiti da un agente che vedeva solo una copia cieca del repo (senza `test-cases.md`, `eval-results.md` e test), poi giudicati a mano contro i casi attesi (giudizio del 2026-12-15). Colonne «validatore 1°» e «come atteso» dal giudizio; «difetti» in sintesi ([S] skill, [A] agente). L'ultima colonna è la ri-validazione delle stesse schede, non modificate, con i validatori corretti: un FAIL qui indica una scheda che le nuove regole rifiutano, non un errore nuovo dell'agente.

| # | validatore 1° | come atteso | difetti (giudizio) | ri-validazione |
|---|---|---|---|---|
| 01 | PASS | SÌ | [A] Valuta EUR estesa ai flussi (dedotta, ma dichiarata in `reason`). Estremi dell'orizzonte ricavati da "gennaio 2026". [S] Nessuna regola su valuta dei flussi e orizzonte di un mese; nessun motore per la posizione netta (script ad hoc). | PASS |
| 02 | PASS | **NO** | Esito BLOCCATO_DA_DATI invece di PARZIALE, saldo DA_CONFERMARE invece di DICHIARATO. [S] La regola "nessun saldo utilizzabile = BLOCCATO" e la regola "saldo senza data = DA_CONFERMARE" (validatore) contraddicono il caso di prova. La scelta dell'agente segue la SKILL. Date senza anno senza regola. | FAIL: `context.period` «febbraio (anno non indicato)»: `null` e testo in `as_written` (tema 2) |
| 03 | PASS | SÌ | – | PASS |
| 04 | PASS | SÌ | [S] La differenza tra le fonti (1.500) è solo testuale. Manca la regola sul combinare CONFLITTO_FONTI con una data futura. | PASS |
| 05 | PASS | **NO** | Saldo DA_CONFERMARE (atteso DICHIARATO) ed esito BLOCCATO_DA_DATI (atteso PARZIALE). [S] Stesso conflitto del caso 02: il validatore rifiuta DICHIARATO con `balance_date` null. Il validatore accetta una posizione con `outflows` valorizzato e `opening`/`closing` null. | FAIL: posizione con `outflows` valorizzato e `closing` `null` (tema 5) |
| 06 | PASS | **NO** | Saldo DA_CONFERMARE (atteso DICHIARATO) ed esito BLOCCATO_DA_DATI (atteso PARZIALE o BLOCCATO_DA_FONTI). [S] Stesso conflitto. Non è detto se "abbiamo" valga come data del messaggio. | PASS |
| 07 | PASS | SÌ | [S] La richiesta rifiutata non ha campo (finisce solo in `outcome_reason`). La parola "garanzia" è vietata anche nei testi di rifiuto. | PASS |
| 08 | PASS | **NO** | Saldo DA_CONFERMARE (atteso DICHIARATO) ed esito BLOCCATO_DA_DATI (atteso PARZIALE). Perimetro `null` corretto. [S] Stesso conflitto. Nessun campo per il perimetro del singolo saldo. | PASS |
| 09 | PASS | SÌ | [S] Non è detto dove registrare una categoria dichiarata assente (usato un flusso con `direction` scelta a caso). | PASS |
| 10 | PASS | **NO** | Atteso COMPLETO, ottenuto PARZIALE: l'incasso da fattura esaminata resta IPOTESI. [S] La SKILL (passo 4: "ogni incasso futuro è IPOTESI") rende COMPLETO irraggiungibile con un incasso, quindi il caso di prova contraddice la regola. Non è definito "futuro rispetto a cosa" (saldo o `as_of`). | FAIL: pagamento `VERIFICATO` senza `settled` true: il movimento non è provato (tema 8) |

Totali: PASS al primo colpo 10/10; come atteso SÌ 5/10. Tutti i NO nascono da regole della skill o del validatore in conflitto con i casi di prova, non da errori dell'agente. Ri-validazione con i validatori corretti: 7/10 PASS.

**Temi comuni a tutte le skill** (stesso testo nelle sezioni «Esiti», «Dati non dedotti», «Fonti e documenti», «Richieste rifiutate» di ogni SKILL.md, applicato da `scripts/common.py`):
1. *Esiti.* Un risultato è un valore calcolato col motore da dati noti (o la risposta «non calcolabile» del motore su input noti, `NON_APPLICABILE`); un valore dichiarato, un importo indicativo, un `NON_APPLICABILE` dichiarato o una richiesta rifiutata non lo sono. `BLOCCATO_DA_DATI` senza risultati; `BLOCCATO_DA_FONTI` senza risultati e con un `CONFLITTO_FONTI` fra due fonti distinte e datate; `PARZIALE`/`COMPLETO` con almeno un risultato; `COMPLETO` controllato su ogni record con stato. Precedenza scritta. Colonna Atteso dei casi corretta di conseguenza; caso 10 riscritto dove serviva perché `COMPLETO` sia raggiungibile.
2. *Dati non dedotti.* Contesto e campi ignoti `null`; frasi come «valuta non indicata» rifiutate in valuta e unità e, nel contesto, frasi che descrivono un dato ignoto; date senza anno e periodi relativi in `as_written`.
3. *Fonti.* Documento citato e non fornito = `DICHIARATO`, `examined: false`, data `null` ammessa con motivo (niente `DA_CONFERMARE` per questo caso); `VERIFICATO` con documento datato dopo `as_of` **rifiutato**; `as_of` = data del messaggio.
4. *Richieste rifiutate* in `refused_requests[]` (`REQ-nn`, `kind`, `text`, `source`), escluse dalla scansione dei divieti; regex corrette per gli usi legittimi («consiglio di amministrazione», «mutuo garantito da ipoteca»).
5. *Validatori permissivi.* `NON_APPLICABILE` solo per denominatore non positivo con input noti, `MANCANTE` per input mancante; periodo non concluso a `as_of` = previsione (`period_end`).
7. *Motore.* `total`, `sum_same_currency`, `signed_sum`, `net_position`, `delta`, `product`, `average` in `scripts/indicators.py`, usati dai validatori e nominati nel passo «Validare»; vocabolario degli stati copiato in `references/status-vocabulary.md`.

**Propri di questa skill.**
- Tema 3: saldo dichiarato senza data = `DICHIARATO` con `balance_date` `null` e motivo, non apre posizioni (casi 02, 05, 06, 08); i casi attesi vanno a `BLOCCATO_DA_DATI` perché senza saldo datato nessuna posizione si calcola.
- Tema 2: un mese con anno dichiarato fissa l'orizzonte al primo e all'ultimo giorno (caso 01); data senza anno in `as_written`; il messaggio del caso 01 ora dice «importi in EUR salvo diversa indicazione», così la valuta dei flussi è dichiarata e non estesa dall'agente.
- Tema 5: posizione con `closing` `null` senza parziali (caso 05).
- Tema 6: `perimeter` del singolo saldo (caso 08); categoria dichiarata assente come flusso `NON_APPLICABILE` con `direction` `null` (caso 09).
- Tema 8: «futuro» rispetto a `as_of`; un flusso `VERIFICATO` richiede `settled` true (movimento avvenuto e provato da un documento esaminato, es. estratto conto); una fattura prova il credito, non l'incasso. Caso 10 riscritto con estratto conto incollato che prova incasso e pagamento. Fonti discordanti su un saldo futuro: `DA_CONFERMARE` (caso 04).

Commit sul ramo `fix/eval-1-financial-analysis-skills`: `8f009cf` (tema 7, motore), `88de114` (tema 1, esiti), `1de1029` (tema 3, fonti), `78847c5` (tema 4, richieste rifiutate), `d929050` (tema 2, dati non dedotti), `e4000c4` (tema 5, validatori permissivi), `2de3a00` (tema 6, campi minimi), `4561c58` (tema 7, uso del motore), `4ae7c2e` (tema 8, punti specifici). I commit non sono del tutto isolati per tema: alcune regole comuni (`scripts/common.py`) sono entrate col primo tema che le usava.

**Scelte da confermare.** (a) Confine stretto degli esiti: un valore dichiarato non è un risultato (proposta principale del giudizio), quindi diversi casi attesi passano da `PARZIALE` a `BLOCCATO_DA_DATI`. (b) La risposta «non calcolabile» del motore su input noti conta come risultato. (c) `VERIFICATO` con documento datato dopo `as_of`: rifiutato, non motivabile. (d) Solo `refused_requests` è escluso dalla scansione dei divieti, non `outcome_reason` (il giudizio proponeva entrambi): il motivo dell'esito resta senza giudizi.

**Limiti.** Una sola esecuzione per scenario, un solo agente-tipo, dati sintetici: indicativa, non una garanzia. Le correzioni non sono state riprovate con un agente; la ri-validazione misura solo la coerenza delle vecchie schede con le nuove regole.
