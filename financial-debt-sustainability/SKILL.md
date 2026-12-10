---
name: financial-debt-sustainability
description: Valuta capacità di servizio del debito e sostenibilità con fonti, ipotesi e indicatori verificabili.
---
# Valuta capacità di servizio del debito e sostenibilità

## Scopo
Supporto analitico all'impresa, non revisione legale o giudizio creditizio.

## Input
Bilanci o prospetti identificati, periodo, valuta, perimetro, fonti e data, dati dichiarati e ipotesi. Distinguere dato mancante da zero.

## Procedura
Acquisisci scadenziario, tassi, covenant effettivi e flussi disponibili per servizio debito. Calcola DSCR come CFADS/servizio debito del periodo, specificando definizione CFADS, e copertura interessi con numeratore esplicito. Non assumere soglie bancarie né confondere EBITDA con cassa. Segnala rifinanziamenti, concentrazioni e dati mancanti.

## Output
Prospetto con ID, periodo, valore, unità, formula, fonte, stato e motivazione; riconciliazioni, lacune e verifiche pendenti. Per indicatori usare [contratto comune](../references/indicator-contract.md).

## Controlli
Non inventare dati, parametri, benchmark o soglie. Stati VERIFICATO, DICHIARATO, IPOTESI, PROPOSTA, MANCANTE, NON_APPLICABILE; esiti COMPLETO, PARZIALE, BLOCCATO_DA_DATI. Separare analisi aziendale da regole dei bandi. Nessun impegno finanziario o azione esterna.
