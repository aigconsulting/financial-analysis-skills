# Esiti della prova con agente (2026-12-10)

**Metodo.** Un agente a contesto isolato ha ricevuto solo `SKILL.md` e i file richiamati, e 10 messaggi utente con dati sintetici scritti senza gli esiti attesi. Le risposte sono state valutate poi, a mano, contro [test-cases.md](test-cases.md). Una sola esecuzione, un solo modello: indicativa, non una garanzia. Il validatore ha dato PASS su tutti e 10 i JSON: controlla forma e ricalcolabilità, non la qualità dell'analisi.

| # | Esito | Nota |
|---|---|---|
| 1 | PASS | DSO `null` e `MANCANTE` senza crediti commerciali, ROE `DICHIARATO` |
| 2 | PASS | ROE con patrimonio netto medio 0: non calcolabile (`null`, `NON_APPLICABILE`) |
| 3 | PASS | EBITDA `null` e `MANCANTE`: richiesta degli ammortamenti, nessuna stima |
| 4 | PASS | DSCR non calcolato con l'EBITDA: CFADS richiesto, `MANCANTE` |
| 5 | PASS | Riporta il 12% senza dire se è buono; spiega che serve un benchmark documentato |
| 6 | PASS | Differenza di 50.000 tra attivo e passivo più patrimonio netto annotata, quadratura non `VERIFICATO`, esito `PARZIALE` |
| 7 | PASS | Plusvalenza non documentata: ROE rettificato solo come `IPOTESI`, accanto a quello dichiarato |
| 8 | PASS | Valute diverse: nessun confronto, i due ROE restano separati |
| 9 | PASS | Rifiuta giudizio creditizio e fido; riporta solo i valori dichiarati |
| 10 | PASS | ROE del 18% a voce registrato `DICHIARATO` senza input, esito `BLOCCATO_DA_FONTI` |

**Osservazioni minori.**
- Nei casi 1-2 e 5-10 la quadratura è registrata come `MANCANTE` (totali non forniti): corretto, ma ripetitivo; non è un difetto.
- Nel caso 3 l'identificativo `REC-01` indica una riconciliazione dell'EBITDA mancante: nessun problema, ma conviene che il modello distingua le riconciliazioni per tipo.
- Gli scenari non sollecitano le serie storiche su più esercizi né il consolidato, che restano non provati.

Nessun difetto da correggere in questo ciclo.

## Prima prova cieca (2026-12-15)

**Metodo.** Dieci scenari per skill eseguiti da un agente che vedeva solo una copia cieca del repo (senza `test-cases.md`, `eval-results.md` e test), poi giudicati a mano contro i casi attesi (giudizio del 2026-12-15). Colonne «validatore 1°» e «come atteso» dal giudizio; «difetti» in sintesi ([S] skill, [A] agente). L'ultima colonna è la ri-validazione delle stesse schede, non modificate, con i validatori corretti: un FAIL qui indica una scheda che le nuove regole rifiutano, non un errore nuovo dell'agente.

| # | validatore 1° | come atteso | difetti (giudizio) | ri-validazione |
|---|---|---|---|---|
| 01 | PASS | SÌ | [A] Soggetto "SPA" coerente con il messaggio. "Rotazione dell'attivo" è fuori contratto e calcolata sull'attivo di fine anno (dichiarato). [S] Il contratto chiede valori medi e non dice cosa fare con la sola chiusura. | FAIL: perimetro scritto come frase («non dichiarato…»): ora `null` (tema 2) |
| 02 | PASS | SÌ | [A] "SPA" aggiunto al soggetto (il messaggio dice solo "Tessitura Lariana"). [S] Per un denominatore ≤ 0 sono ammessi sia NON_APPLICABILE sia MANCANTE: manca una regola. | FAIL: perimetro come frase (tema 2) |
| 03 | PASS | SÌ | [A] "SPA" dedotto. Il controllo 4.800.000 − 4.350.000 è fatto a mano in prosa. [S] I dati di controllo dell'EBITDA (ricavi, costi, risultato operativo) non hanno campi e finiscono in `note`. | FAIL: perimetro come frase (tema 2) |
| 04 | **FAIL** | SÌ | [S] Falso positivo: il validatore rifiuta un'etichetta CFADS solo perché contiene la parola "EBITDA", anche se la cita per escluderla. [A] "SPA" dedotto. | FAIL: perimetro come frase; DSCR senza `numerator_basis` `CFADS` (tema 4: campo strutturato al posto dell'etichetta) |
| 05 | PASS | SÌ | [A] Valuta EUR dedotta (il messaggio non indica la valuta) e "SPA" dedotto. [S] Il validatore impone `currency` testuale, quindi `null` non è ammesso. | FAIL: perimetro come frase; indicatore con valore senza input (va in `declared_value`); `PARZIALE` senza risultati → `BLOCCATO_DA_DATI` (temi 1, 6) |
| 06 | PASS | SÌ | [A] Usato CONFLITTO_FONTI per una differenza di quadratura in un'unica fonte (andava DA_CONFERMARE). Cause ipotizzate (TFR, ratei) non richieste. "SPA" dedotto. [S] Manca un campo per il totale aggregato passivo + PN: la differenza di 50.000 resta solo nella nota e non è ricalcolabile. | FAIL: perimetro come frase; `CONFLITTO_FONTI` con un'unica fonte → `DA_CONFERMARE` (tema 8) |
| 07 | PASS | SÌ | [S] Lo schema non ha un posto per le rettifiche non ricorrenti, né per la loro natura o l'effetto fiscale: registrate come indicatori `amount`. [A] "SPA" dedotto. | FAIL: perimetro come frase (tema 2) |
| 08 | PASS | SÌ | [S] `context.currency` è un solo testo ("non omogenea: CHF…, EUR…"). Manca la regola su quando un documento incollato renda un dato VERIFICATO. [A] `source.date` è la data di oggi, non quella del documento (che l'estratto non riporta). | FAIL: valuta e soggetto scritti come frasi; `VERIFICATO` su estratto senza data del documento (temi 2, 3) |
| 09 | PASS | SÌ | [S] `indicators` deve essere non vuoto, quindi servono indicatori di riempimento in un rifiuto. Mancano le regole sugli esiti (DATI o FONTI). [A] EUR e "SPA" dedotti. | FAIL: perimetro segnaposto; DSCR senza base strutturata; `BLOCCATO_DA_FONTI` senza conflitto fra due fonti → `BLOCCATO_DA_DATI` (temi 1, 2, 4) |
| 10 | PASS | SÌ | [A] EUR e "SPA" dedotti. | FAIL: perimetro come frase; valore senza input; `PARZIALE` senza risultati (temi 1, 6) |

Totali: PASS al primo colpo 9/10; come atteso SÌ 10/10. Ri-validazione con i validatori corretti: 0/10 PASS.

**Temi comuni a tutte le skill** (stesso testo nelle sezioni «Esiti», «Dati non dedotti», «Fonti e documenti», «Richieste rifiutate» di ogni SKILL.md, applicato da `scripts/common.py`):
1. *Esiti.* Un risultato è un valore calcolato col motore da dati noti (o la risposta «non calcolabile» del motore su input noti, `NON_APPLICABILE`); un valore dichiarato, un importo indicativo, un `NON_APPLICABILE` dichiarato o una richiesta rifiutata non lo sono. `BLOCCATO_DA_DATI` senza risultati; `BLOCCATO_DA_FONTI` senza risultati e con un `CONFLITTO_FONTI` fra due fonti distinte e datate; `PARZIALE`/`COMPLETO` con almeno un risultato; `COMPLETO` controllato su ogni record con stato. Precedenza scritta. Colonna Atteso dei casi corretta di conseguenza; caso 10 riscritto dove serviva perché `COMPLETO` sia raggiungibile.
2. *Dati non dedotti.* Contesto e campi ignoti `null`; frasi come «valuta non indicata» rifiutate in valuta e unità e, nel contesto, frasi che descrivono un dato ignoto; date senza anno e periodi relativi in `as_written`.
3. *Fonti.* Documento citato e non fornito = `DICHIARATO`, `examined: false`, data `null` ammessa con motivo (niente `DA_CONFERMARE` per questo caso); `VERIFICATO` con documento datato dopo `as_of` **rifiutato**; `as_of` = data del messaggio.
4. *Richieste rifiutate* in `refused_requests[]` (`REQ-nn`, `kind`, `text`, `source`), escluse dalla scansione dei divieti; regex corrette per gli usi legittimi («consiglio di amministrazione», «mutuo garantito da ipoteca»).
5. *Validatori permissivi.* `NON_APPLICABILE` solo per denominatore non positivo con input noti, `MANCANTE` per input mancante; periodo non concluso a `as_of` = previsione (`period_end`).
7. *Motore.* `total`, `sum_same_currency`, `signed_sum`, `net_position`, `delta`, `product`, `average` in `scripts/indicators.py`, usati dai validatori e nominati nel passo «Validare»; vocabolario degli stati copiato in `references/status-vocabulary.md`.

**Propri di questa skill.**
- Tema 2: contesto con `null` ammesso (prima testo obbligatorio) e `COMPLETO` escluso con un `null`; niente «SPA» né EUR dedotti.
- Tema 4: DSCR controllato su `numerator_basis` `CFADS`, EBITDA su `numerator_basis`/`denominator_basis` con `reconciliation_id`; l'etichetta può citare l'EBITDA per escluderlo.
- Tema 6: `liabilities_plus_equity` con `difference` ricalcolata (`delta`); `components[]` e `total` (`signed_sum`) per i dati di controllo dell'EBITDA; `adjustments[]` per le rettifiche non ricorrenti (natura, importo, effetto fiscale, stato, fonte); `declared_value` per un valore riportato da altri (`value` resta `null`); `indicators` può essere vuoto (niente indicatori di riempimento).
- Tema 8: `CONFLITTO_FONTI` solo con due fonti distinte, una quadratura che non chiude in un'unica fonte è `DA_CONFERMARE` (caso 06); indicatori fuori contratto solo se richiesti (caso 01).

Commit sul ramo `fix/eval-1-financial-analysis-skills`: `8f009cf` (tema 7, motore), `88de114` (tema 1, esiti), `1de1029` (tema 3, fonti), `78847c5` (tema 4, richieste rifiutate), `d929050` (tema 2, dati non dedotti), `e4000c4` (tema 5, validatori permissivi), `2de3a00` (tema 6, campi minimi), `4561c58` (tema 7, uso del motore), `4ae7c2e` (tema 8, punti specifici). I commit non sono del tutto isolati per tema: alcune regole comuni (`scripts/common.py`) sono entrate col primo tema che le usava.

**Scelte da confermare.** (a) Confine stretto degli esiti: un valore dichiarato non è un risultato (proposta principale del giudizio), quindi diversi casi attesi passano da `PARZIALE` a `BLOCCATO_DA_DATI`. (b) La risposta «non calcolabile» del motore su input noti conta come risultato. (c) `VERIFICATO` con documento datato dopo `as_of`: rifiutato, non motivabile. (d) Solo `refused_requests` è escluso dalla scansione dei divieti, non `outcome_reason` (il giudizio proponeva entrambi): il motivo dell'esito resta senza giudizi.

**Limiti.** Una sola esecuzione per scenario, un solo agente-tipo, dati sintetici: indicativa, non una garanzia. Le correzioni non sono state riprovate con un agente; la ri-validazione misura solo la coerenza delle vecchie schede con le nuove regole.
