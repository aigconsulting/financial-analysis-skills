# Esiti delle prove con agente

## Prima prova cieca (2026-12-15)

**Metodo.** Dieci scenari per skill eseguiti da un agente che vedeva solo una copia cieca del repo (senza `test-cases.md`, `eval-results.md` e test), poi giudicati a mano contro i casi attesi (giudizio del 2026-12-15). Colonne «validatore 1°» e «come atteso» dal giudizio; «difetti» in sintesi ([S] skill, [A] agente). L'ultima colonna è la ri-validazione delle stesse schede, non modificate, con i validatori corretti: un FAIL qui indica una scheda che le nuove regole rifiutano, non un errore nuovo dell'agente.

| # | validatore 1° | come atteso | difetti (giudizio) | ri-validazione |
|---|---|---|---|---|
| 01 | PASS | SÌ | [S] Nessuna categoria di ipotesi per gli oneri finanziari (`assumption_ids` vuoto). Nessun motore per volume × prezzo e per le riconciliazioni (script ad hoc). | PASS |
| 02 | PASS | **NO** | Esito BLOCCATO_DA_DATI invece di PARZIALE. [S] La SKILL ("nessuna ipotesi o voce utilizzabile = BLOCCATO", e l'indicativo non è utilizzabile) contraddice il caso di prova. Il ricavo totale non ha categoria (`category` null). | PASS |
| 03 | PASS | SÌ | – | PASS |
| 04 | PASS | SÌ | [S] `sources` non ha un campo `amount` (in cash esiste): le cifre 500.000 e 520.000 finiscono nel testo di `ref`. Il template elenca `source` e non `sources`. | PASS |
| 05 | PASS | SÌ | [S] Il ricavo totale non ha categoria. | FAIL: `PARZIALE` senza risultati calcolati → `BLOCCATO_DA_DATI` (tema 1) |
| 06 | PASS | SÌ | – | FAIL: `PARZIALE` senza risultati calcolati → `BLOCCATO_DA_DATI` (tema 1) |
| 07 | PASS | SÌ | [S] La richiesta rifiutata e i mutui o leasing citati non hanno posto (finiscono in un GAP NON_APPLICABILE). | PASS |
| 08 | PASS | SÌ | [S] Il ricavo totale non ha categoria. Il dato "esistono controllate" non ha campo. | FAIL: `PARZIALE` senza risultati calcolati → `BLOCCATO_DA_DATI` (tema 1) |
| 09 | PASS | SÌ | [S] Il `kind` di un'assenza dichiarata non è definito. Gli anni del "triennio" restano ignoti. | PASS |
| 10 | PASS | SÌ | [A] Il COMPLETO dipende da un estratto inventato ben oltre il messaggio (CE e RF 2025, SP e RF 2026). Oneri finanziari collegati in modo forzato a FINANZIAMENTI. [S] Il validatore confronta il periodo "2026" con `as_of` come stringa, quindi non riconosce l'anno in corso come previsione. Non è indicato come trattare la cassa iniziale di un anno di piano. | FAIL: voce 2026 storica con `as_of` 2026-12-15: l'anno non è concluso, è previsione (tema 5) |

Totali: PASS al primo colpo 10/10; come atteso SÌ 9/10. Ri-validazione con i validatori corretti: 6/10 PASS.

**Temi comuni a tutte le skill** (stesso testo nelle sezioni «Esiti», «Dati non dedotti», «Fonti e documenti», «Richieste rifiutate» di ogni SKILL.md, applicato da `scripts/common.py`):
1. *Esiti.* Un risultato è un valore calcolato col motore da dati noti (o la risposta «non calcolabile» del motore su input noti, `NON_APPLICABILE`); un valore dichiarato, un importo indicativo, un `NON_APPLICABILE` dichiarato o una richiesta rifiutata non lo sono. `BLOCCATO_DA_DATI` senza risultati; `BLOCCATO_DA_FONTI` senza risultati e con un `CONFLITTO_FONTI` fra due fonti distinte e datate; `PARZIALE`/`COMPLETO` con almeno un risultato; `COMPLETO` controllato su ogni record con stato. Precedenza scritta. Colonna Atteso dei casi corretta di conseguenza; caso 10 riscritto dove serviva perché `COMPLETO` sia raggiungibile.
2. *Dati non dedotti.* Contesto e campi ignoti `null`; frasi come «valuta non indicata» rifiutate in valuta e unità e, nel contesto, frasi che descrivono un dato ignoto; date senza anno e periodi relativi in `as_written`.
3. *Fonti.* Documento citato e non fornito = `DICHIARATO`, `examined: false`, data `null` ammessa con motivo (niente `DA_CONFERMARE` per questo caso); `VERIFICATO` con documento datato dopo `as_of` **rifiutato**; `as_of` = data del messaggio.
4. *Richieste rifiutate* in `refused_requests[]` (`REQ-nn`, `kind`, `text`, `source`), escluse dalla scansione dei divieti; regex corrette per gli usi legittimi («consiglio di amministrazione», «mutuo garantito da ipoteca»).
5. *Validatori permissivi.* `NON_APPLICABILE` solo per denominatore non positivo con input noti, `MANCANTE` per input mancante; periodo non concluso a `as_of` = previsione (`period_end`).
7. *Motore.* `total`, `sum_same_currency`, `signed_sum`, `net_position`, `delta`, `product`, `average` in `scripts/indicators.py`, usati dai validatori e nominati nel passo «Validare»; vocabolario degli stati copiato in `references/status-vocabulary.md`.

**Propri di questa skill.**
- Tema 1: un ricavo indicativo o dichiarato senza calcolo non è un risultato (caso 02 → `BLOCCATO_DA_DATI`).
- Tema 5: il periodo si confronta con `as_of` sull'ultimo giorno (`period_end`): l'anno in corso è previsione (caso 10).
- Tema 6: categorie `RICAVI_TOTALI` (casi 02, 05, 08) e `ONERI_FINANZIARI` (casi 01, 10; facoltativa per `COMPLETO`); `sources[].amount` nei conflitti (caso 04); `CASSA_INIZIALE` di un anno di piano riportata dalla cassa finale storica con `carried_from` (caso 10); assenza dichiarata = ipotesi `kind` `dato`, `NON_APPLICABILE` (caso 09).
- Tema 7: volume × prezzo con `product`, differenze delle riconciliazioni con `signed_sum`.
- Caso 10 riscritto: il messaggio incolla bilancio 2025 e budget 2026 approvato (CdA 20/11/2026) con tutti i dati usati, così il caso non richiede estratti inventati.

Commit sul ramo `fix/eval-1-financial-analysis-skills`: `8f009cf` (tema 7, motore), `88de114` (tema 1, esiti), `1de1029` (tema 3, fonti), `78847c5` (tema 4, richieste rifiutate), `d929050` (tema 2, dati non dedotti), `e4000c4` (tema 5, validatori permissivi), `2de3a00` (tema 6, campi minimi), `4561c58` (tema 7, uso del motore), `4ae7c2e` (tema 8, punti specifici). I commit non sono del tutto isolati per tema: alcune regole comuni (`scripts/common.py`) sono entrate col primo tema che le usava.

**Scelte da confermare.** (a) Confine stretto degli esiti: un valore dichiarato non è un risultato (proposta principale del giudizio), quindi diversi casi attesi passano da `PARZIALE` a `BLOCCATO_DA_DATI`. (b) La risposta «non calcolabile» del motore su input noti conta come risultato. (c) `VERIFICATO` con documento datato dopo `as_of`: rifiutato, non motivabile. (d) Solo `refused_requests` è escluso dalla scansione dei divieti, non `outcome_reason` (il giudizio proponeva entrambi): il motivo dell'esito resta senza giudizi.

**Limiti.** Una sola esecuzione per scenario, un solo agente-tipo, dati sintetici: indicativa, non una garanzia. Le correzioni non sono state riprovate con un agente; la ri-validazione misura solo la coerenza delle vecchie schede con le nuove regole.
