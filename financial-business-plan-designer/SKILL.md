---
name: financial-business-plan-designer
description: Costruisce un piano economico finanziario coerente con fonti, ipotesi e indicatori verificabili.
---
# Costruisce un piano economico finanziario coerente

## Scopo
Supporto analitico all'impresa, non revisione legale o giudizio creditizio.

## Input
Bilanci o prospetti identificati, periodo, valuta, perimetro, fonti e data, dati dichiarati e ipotesi. Distinguere dato mancante da zero.

## Procedura
Definisci ricavi per volumi e prezzi, costi variabili e fissi, CAPEX, ammortamenti, capitale circolante, finanziamenti e imposte come ipotesi distinte. Riconcilia conto economico, stato patrimoniale e rendiconto finanziario per periodo; segnala quadrature mancanti. Non trasformare obiettivi commerciali in previsioni certe.

## Output
Prospetto con ID, periodo, valore, unità, formula, fonte, stato e motivazione; riconciliazioni, lacune e verifiche pendenti. Per indicatori usare [contratto comune](../references/indicator-contract.md).

## Controlli
Non inventare dati, parametri, benchmark o soglie. Stati VERIFICATO, DICHIARATO, IPOTESI, PROPOSTA, MANCANTE, NON_APPLICABILE; esiti COMPLETO, PARZIALE, BLOCCATO_DA_DATI. Separare analisi aziendale da regole dei bandi. Nessun impegno finanziario o azione esterna.
