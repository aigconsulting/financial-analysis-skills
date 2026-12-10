---
name: financial-statement-analyzer
description: Analizza bilanci e indicatori aziendali con fonti, ipotesi e indicatori verificabili.
---
# Analizza bilanci e indicatori aziendali

## Scopo
Supporto analitico all'impresa, non revisione legale o giudizio creditizio.

## Input
Bilanci o prospetti identificati, periodo, valuta, perimetro, fonti e data, dati dichiarati e ipotesi. Distinguere dato mancante da zero.

## Procedura
Acquisisci bilanci omogenei, principi contabili, periodi, valuta e perimetro consolidato. Riconcilia attivo, passivo e patrimonio netto; separa poste ricorrenti, straordinarie e rettifiche documentate. Calcola margine operativo, EBITDA solo con riconciliazione esplicita, ROE, ROA, liquidità e indebitamento con denominatori dichiarati. Non usare soglie universali. Restituisci serie storica e anomalie.

## Output
Prospetto con ID, periodo, valore, unità, formula, fonte, stato e motivazione; riconciliazioni, lacune e verifiche pendenti. Per indicatori usare [contratto comune](../references/indicator-contract.md).

## Controlli
Non inventare dati, parametri, benchmark o soglie. Stati VERIFICATO, DICHIARATO, IPOTESI, PROPOSTA, MANCANTE, NON_APPLICABILE; esiti COMPLETO, PARZIALE, BLOCCATO_DA_DATI. Separare analisi aziendale da regole dei bandi. Nessun impegno finanziario o azione esterna.
