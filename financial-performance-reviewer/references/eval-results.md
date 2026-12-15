# Esiti delle prove con agente

## Prima prova cieca (2026-12-15)

**Metodo.** Dieci scenari per skill eseguiti da un agente che vedeva solo una copia cieca del repo (senza `test-cases.md`, `eval-results.md` e test), poi giudicati a mano contro i casi attesi (giudizio del 2026-12-15). Colonne «validatore 1°» e «come atteso» dal giudizio; «difetti» in sintesi ([S] skill, [A] agente). L'ultima colonna è la ri-validazione delle stesse schede, non modificate, con i validatori corretti: un FAIL qui indica una scheda che le nuove regole rifiutano, non un errore nuovo dell'agente.

| # | validatore 1° | come atteso | difetti (giudizio) | ri-validazione |
|---|---|---|---|---|
| 01 | PASS | SÌ | [S] Nessuna funzione del motore per il delta (sottrazione nello script). | PASS |
| 02 | PASS | **NO** | Esito BLOCCATO_DA_DATI invece di PARZIALE. [S] La SKILL ("nessun indicatore producibile = BLOCCATO", e il validatore rifiuta BLOCCATO solo con un valore) contraddice il caso di prova. `period_days` mancante non ha uno stato proprio. | PASS |
| 03 | PASS | SÌ | – | PASS |
| 04 | PASS | SÌ | [S] Le cifre in conflitto (24.000 e 22.500) sono solo nella `note` (le `sources` non hanno `amount`). Il template non cita `sources` per gli input. Imposte e risultato ante imposte non hanno posto. | PASS |
| 05 | PASS | SÌ | – | FAIL: `PARZIALE` senza risultati calcolati → `BLOCCATO_DA_DATI` (tema 1) |
| 06 | PASS | SÌ | – | FAIL: `PARZIALE` senza risultati calcolati → `BLOCCATO_DA_DATI` (tema 1) |
| 07 | PASS | SÌ | [S] Falso positivo: `MERIT_PATTERNS` rifiuta "continuità aziendale" e "garantita" anche dentro un rifiuto, e l'agente ha dovuto riformulare il JSON. La richiesta rifiutata non ha campo. | PASS |
| 08 | PASS | SÌ | [S] Validatore permissivo: con valuta `null` sia nel contesto sia negli input, il ROE si calcola come "omogeneo". [A] Soggetto "Holding (denominazione non indicata nel messaggio)": un segnaposto travestito da frase. | FAIL: soggetto «Holding (denominazione non indicata nel messaggio)»: `null` (tema 2); il ROE con valuta ignota rispetta la nuova regola (stessa fonte, `DICHIARATO`, lacuna aperta) |
| 09 | PASS | SÌ | [S] Non c'è un esito per un indicatore NON_APPLICABILE senza altri dati. | PASS |
| 10 | PASS | SÌ | [A] Estratto inventato e modellato per fornire il PN medio, così da non calcolarlo. [S] Il motore non fa medie e la SKILL non dice come ottenere il PN medio. `context.period` ha un solo anno anche quando la scheda copre due esercizi. | PASS |

Totali: PASS al primo colpo 10/10; come atteso SÌ 9/10. Ri-validazione con i validatori corretti: 7/10 PASS.

**Temi comuni a tutte le skill** (stesso testo nelle sezioni «Esiti», «Dati non dedotti», «Fonti e documenti», «Richieste rifiutate» di ogni SKILL.md, applicato da `scripts/common.py`):
1. *Esiti.* Un risultato è un valore calcolato col motore da dati noti (o la risposta «non calcolabile» del motore su input noti, `NON_APPLICABILE`); un valore dichiarato, un importo indicativo, un `NON_APPLICABILE` dichiarato o una richiesta rifiutata non lo sono. `BLOCCATO_DA_DATI` senza risultati; `BLOCCATO_DA_FONTI` senza risultati e con un `CONFLITTO_FONTI` fra due fonti distinte e datate; `PARZIALE`/`COMPLETO` con almeno un risultato; `COMPLETO` controllato su ogni record con stato. Precedenza scritta. Colonna Atteso dei casi corretta di conseguenza; caso 10 riscritto dove serviva perché `COMPLETO` sia raggiungibile.
2. *Dati non dedotti.* Contesto e campi ignoti `null`; frasi come «valuta non indicata» rifiutate in valuta e unità e, nel contesto, frasi che descrivono un dato ignoto; date senza anno e periodi relativi in `as_written`.
3. *Fonti.* Documento citato e non fornito = `DICHIARATO`, `examined: false`, data `null` ammessa con motivo (niente `DA_CONFERMARE` per questo caso); `VERIFICATO` con documento datato dopo `as_of` **rifiutato**; `as_of` = data del messaggio.
4. *Richieste rifiutate* in `refused_requests[]` (`REQ-nn`, `kind`, `text`, `source`), escluse dalla scansione dei divieti; regex corrette per gli usi legittimi («consiglio di amministrazione», «mutuo garantito da ipoteca»).
5. *Validatori permissivi.* `NON_APPLICABILE` solo per denominatore non positivo con input noti, `MANCANTE` per input mancante; periodo non concluso a `as_of` = previsione (`period_end`).
7. *Motore.* `total`, `sum_same_currency`, `signed_sum`, `net_position`, `delta`, `product`, `average` in `scripts/indicators.py`, usati dai validatori e nominati nel passo «Validare»; vocabolario degli stati copiato in `references/status-vocabulary.md`.

**Propri di questa skill.**
- Tema 1: un indicatore solo dichiarato non è un risultato (caso 02 → `BLOCCATO_DA_DATI`); un `NON_APPLICABILE` dichiarato dall'utente («non teniamo scorte») non lo è (caso 09 → `BLOCCATO_DA_DATI`), mentre lo è la risposta «non calcolabile» del motore su input noti.
- Tema 5: con valuta del contesto `null` un rapporto si calcola solo fra input senza valuta della stessa fonte, stato al più `DICHIARATO` e lacuna `EVD` aperta che chiede la valuta (caso 08); periodo non concluso = previsione.
- Tema 6: `sources[].amount` nei conflitti (caso 04); input `IMPOSTE` e `RISULTATO_ANTE_IMPOSTE` (caso 04); saldi puntuali e `average_of` per i valori medi (caso 10); `context.period` come intervallo `YYYY/YYYY` (caso 10).
- Tema 7: `delta` per i confronti, `average` per i medi; con il solo saldo di chiusura il medio resta `MANCANTE` (contratto indicatori).
- Caso 10 riscritto: il messaggio incolla i saldi di patrimonio netto di inizio e fine periodo; il medio è calcolato dal motore.

Commit sul ramo `fix/eval-1-financial-analysis-skills`: `8f009cf` (tema 7, motore), `88de114` (tema 1, esiti), `1de1029` (tema 3, fonti), `78847c5` (tema 4, richieste rifiutate), `d929050` (tema 2, dati non dedotti), `e4000c4` (tema 5, validatori permissivi), `2de3a00` (tema 6, campi minimi), `4561c58` (tema 7, uso del motore), `4ae7c2e` (tema 8, punti specifici). I commit non sono del tutto isolati per tema: alcune regole comuni (`scripts/common.py`) sono entrate col primo tema che le usava.

**Scelte da confermare.** (a) Confine stretto degli esiti: un valore dichiarato non è un risultato (proposta principale del giudizio), quindi diversi casi attesi passano da `PARZIALE` a `BLOCCATO_DA_DATI`. (b) La risposta «non calcolabile» del motore su input noti conta come risultato. (c) `VERIFICATO` con documento datato dopo `as_of`: rifiutato, non motivabile. (d) Solo `refused_requests` è escluso dalla scansione dei divieti, non `outcome_reason` (il giudizio proponeva entrambi): il motivo dell'esito resta senza giudizi.

**Limiti.** Una sola esecuzione per scenario, un solo agente-tipo, dati sintetici: indicativa, non una garanzia. Le correzioni non sono state riprovate con un agente; la ri-validazione misura solo la coerenza delle vecchie schede con le nuove regole.
