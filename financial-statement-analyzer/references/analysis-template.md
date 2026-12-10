# Modello di output: analisi di bilancio

Documento JSON validabile con `python3 scripts/validate_analysis.py <file>` (vedi `example-analysis.json`). Da affiancare in prosa:

1. **Contesto**: soggetto, valuta, periodo, perimetro, data di riferimento.
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI`, con il motivo in una riga.
3. **Riconciliazioni**: quadratura attivo = passivo + patrimonio netto; riconciliazione dell'EBITDA. Ognuna con stato (sigle del [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md)) e nota se c'è una differenza.
4. **Indicatori**: ID `XX-nn`, nome, tipo (`ratio`, `days`, `amount`), periodo, unità, formula, input con etichette, valore, stato, fonte con data, motivo se non calcolabile.
5. **Serie e anomalie**: confronto tra periodi omogenei; anomalie come segnalazioni.
6. **Lacune e verifiche pendenti**: dati richiesti, con il dato che chiuderebbe ciascuna lacuna.

Regole di forma: dato mancante `null` (mai 0); denominatore non positivo = non calcolabile; nessun campo `soglia`, `rating` o `giudizio_creditizio`.
