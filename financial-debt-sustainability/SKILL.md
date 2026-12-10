---
name: financial-debt-sustainability
description: Analizza la capacità di servizio del debito con scadenziario, DSCR da CFADS dichiarato, copertura interessi e leva ricalcolabili, dati mancanti come null e nessun giudizio creditizio.
---
# Valuta capacità di servizio del debito e sostenibilità

## Scopo
Supporto analitico all'impresa: indicatori di servizio del debito ricalcolabili, con fonti, ipotesi e definizioni dichiarate. Non è revisione legale, giudizio creditizio, rating né parere sull'ammissibilità a un finanziamento.

## Input
Soggetto, valuta, periodo, perimetro (individuale o consolidato), data di riferimento; scadenziario del debito (capitale residuo, tasso, scadenza per strumento); covenant effettivi del contratto; flussi disponibili per il servizio del debito (CFADS) con la loro definizione; interessi; EBITDA con riconciliazione; fonti e data, dati dichiarati e ipotesi. Distinguere dato mancante da zero. Stati ammessi, dal [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md) (skills-core 0.4.0): `VERIFICATO`, `DICHIARATO`, `DA_CONFERMARE`, `NON_VERIFICABILE`, `CONFLITTO_FONTI`, `IPOTESI`, `PROPOSTA`, `DECISIONE_APPROVATA`, `MANCANTE`, `NON_APPLICABILE`.

## Procedura
1. **Contesto omogeneo.** Fissare soggetto, valuta, periodo e perimetro. Periodi, valute o perimetri diversi non si confrontano: segnalarli e fermarsi sulla parte non omogenea. Un perimetro ignoto è `null`, non un'ipotesi, e impedisce l'esito `COMPLETO`.
2. **Scadenziario.** Per ogni strumento registrare creditore, capitale residuo, tasso e scadenza. Ciò che l'utente non fornisce è `null` (mai 0, mai un segnaposto) con stato `MANCANTE` e motivo.
3. **Covenant.** Registrare solo covenant effettivi, con il testo e il limite contrattuale se fornito e la fonte. Non assumere limiti bancari tipici: un limite non fornito è `null`.
4. **CFADS e servizio del debito.** Il CFADS deve essere dichiarato dall'utente con la sua definizione; non si ricava dall'EBITDA né lo si confonde con la cassa. Servizio del debito = quota capitale più interessi del periodo, dai dati dello scadenziario o dichiarati.
5. **Indicatori.** Per ciascuno riportare formula, input con etichette (numeratore, denominatore), unità, periodo, fonte e stato, secondo il [contratto](../references/indicator-contract.md): DSCR = CFADS / servizio del debito; copertura interessi con numeratore esplicito (es. EBIT o EBITDA riconciliato); leva con numeratore e denominatore dichiarati. Un denominatore non positivo rende l'indicatore non calcolabile (`null`, con motivo). Un dato mancante è `null`, mai 0.
6. **EBITDA** solo con riconciliazione esplicita (voci e fonte); senza, resta `DICHIARATO` o `MANCANTE`.
7. **Rifinanziamenti, concentrazioni, lacune.** Segnalare scadenze ravvicinate, concentrazione su pochi creditori e dati mancanti, ciascuno con il dato che chiuderebbe la lacuna. Sono segnalazioni da verificare, non conclusioni.
8. **Nessuna soglia né giudizio.** Non dire se un DSCR o una leva è "buono", "sufficiente" o "sostenibile", non usare soglie bancarie o benchmark universali, né rating. Un confronto con un benchmark è ammesso solo se fornito, documentato e omogeneo, ed è riportato come tale.
9. **Validare** con `python3 scripts/validate_debt.py <analisi.json>` e riportare l'esito (`COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI`, `BLOCCATO_DA_FONTI`) con il motivo. `COMPLETO` non è ammesso con perimetro ignoto.

## Output
Analisi strutturata come in [debt-template.md](references/debt-template.md), con esempio sintetico in [example-debt.json](references/example-debt.json): contesto, esito e motivo, scadenziario, covenant, riconciliazioni, indicatori, lacune e verifiche pendenti. Casi di prova: [test-cases.md](references/test-cases.md).

## Guardrail
- Non inventare dati, parametri, benchmark o soglie; non sostituire un dato mancante con 0, con un segnaposto o con una stima non dichiarata.
- `VERIFICATO` solo con fonte esaminata e datata; `DICHIARATO` richiede il riferimento alla fonte.
- Nessun giudizio di merito creditizio, rating, "sostenibile garantito" o ammissibilità al credito; nessun impegno finanziario o azione esterna.
- Separare l'analisi aziendale dalle regole dei bandi, che restano nei cataloghi funding.

## Stato di maturità
Pilota. I casi di [test-cases.md](references/test-cases.md) non sono ancora stati eseguiti con un agente. Il validatore controlla forma e ricalcolabilità, non la qualità dell'analisi.
