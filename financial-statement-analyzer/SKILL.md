---
name: financial-statement-analyzer
description: Analizza bilanci e indicatori con serie ricalcolabili, riconciliazioni esplicite, dati mancanti come null e nessuna soglia o giudizio creditizio.
---
# Analizza bilanci e indicatori aziendali

## Scopo
Supporto analitico all'impresa: indicatori ricalcolabili con fonti e definizioni dichiarate. Non è revisione legale né giudizio creditizio.

## Input
Bilanci o prospetti identificati, periodo, valuta, perimetro (individuale o consolidato), fonti e data, dati dichiarati e ipotesi. Distinguere dato mancante da zero. Stati dal [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md).

## Procedura
1. **Contesto omogeneo.** Fissare soggetto, valuta, periodo e perimetro. Periodi, valute o perimetri diversi non si confrontano: segnalarli e fermarsi sulla parte non omogenea.
2. **Quadratura.** Riconciliare attivo con passivo più patrimonio netto. Una differenza non spiegata blocca lo stato `VERIFICATO` della quadratura e va annotata.
3. **Poste non ricorrenti.** Separare ricorrenti, straordinarie e rettifiche solo se documentate; una rettifica non documentata resta `DICHIARATO` o `IPOTESI`.
4. **Indicatori.** Per ciascuno riportare formula, input (numeratore, denominatore, periodo), unità, fonte e stato; usare `scripts/indicators.py` per ROE, ROA, current ratio, DSCR, DSO, DIO, DPO secondo il [contratto](../references/indicator-contract.md). Un dato mancante è `null`, mai 0. Un denominatore non positivo rende l'indicatore non calcolabile (`null`, con motivo).
5. **EBITDA** solo con riconciliazione esplicita (voci e fonte); **DSCR** solo con CFADS dichiarato e servizio del debito: il CFADS non si ricava dall'EBITDA.
6. **Nessuna soglia.** Non dire se un valore è "buono" o "cattivo", non usare benchmark universali né rating. Un confronto con un benchmark è ammesso solo se fornito, documentato e omogeneo, ed è riportato come tale.
7. **Serie e anomalie.** Restituire la serie storica con eventuali discontinuità e lacune; le anomalie sono segnalazioni da verificare, non conclusioni.
8. **Validare** con `python3 scripts/validate_analysis.py <analisi.json>` e riportare l'esito (`COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI`, `BLOCCATO_DA_FONTI`) con il motivo.

## Output
Analisi strutturata come in [analysis-template.md](references/analysis-template.md), con esempio sintetico in [example-analysis.json](references/example-analysis.json). Casi di prova: [test-cases.md](references/test-cases.md).

## Guardrail
- Non inventare dati, parametri, benchmark o soglie; non sostituire un dato mancante con 0 o con una stima non dichiarata.
- Nessun giudizio creditizio, rating o revisione legale; nessun impegno finanziario o azione esterna.
- Separare l'analisi aziendale dalle regole dei bandi, che restano nei cataloghi funding.

## Stato di maturità
Pilota. I casi di [test-cases.md](references/test-cases.md) sono stati eseguiti una volta con un agente a cui era stata fornita solo la skill ([eval-results.md](references/eval-results.md)); serie storiche e consolidato non sono ancora provati. Il validatore controlla forma e ricalcolabilità, non la qualità dell'analisi.
