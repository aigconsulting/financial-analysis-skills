---
name: financial-cash-management
description: Analizza liquidità, capitale circolante e fabbisogno con fonti, ipotesi e indicatori verificabili.
---
# Analizza liquidità, capitale circolante e fabbisogno

## Scopo
Supporto analitico all'impresa, non revisione legale o giudizio creditizio.

## Input
Bilanci o prospetti identificati, periodo, valuta, perimetro, fonti e data, dati dichiarati e ipotesi. Distinguere dato mancante da zero.

## Procedura
Raccogli saldi iniziali e calendario incassi/pagamenti, scadenze fiscali, debito e vincoli di cassa. Calcola saldo cumulato, picco di fabbisogno e scenari di ritardo; separa crediti commerciali, scorte e debiti operativi. Usa saldi medi per DSO/DIO/DPO con periodo e denominatori coerenti. Delega simulazione incrementale al catalogo investment-simulation-skills.

## Output
Prospetto con ID, periodo, valore, unità, formula, fonte, stato e motivazione; riconciliazioni, lacune e verifiche pendenti. Per indicatori usare [contratto comune](../references/indicator-contract.md).

## Controlli
Non inventare dati, parametri, benchmark o soglie. Stati VERIFICATO, DICHIARATO, IPOTESI, PROPOSTA, MANCANTE, NON_APPLICABILE; esiti COMPLETO, PARZIALE, BLOCCATO_DA_DATI. Separare analisi aziendale da regole dei bandi. Nessun impegno finanziario o azione esterna.
