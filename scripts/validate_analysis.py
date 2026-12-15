#!/usr/bin/env python3
"""Valida un'analisi di bilancio (vedi financial-statement-analyzer/references/analysis-template.md).

Controlla forma, ricalcolabilità e tracciabilità; non valuta la bontà dell'analisi.
Regole: indicatori ricalcolati con scripts/indicators.py, dato mancante = null (mai 0),
denominatore non positivo = non calcolabile, EBITDA solo con riconciliazione,
DSCR con CFADS (mai EBITDA), nessuna soglia, rating o giudizio creditizio.
"""
import json
import math
import re
import sys
from datetime import date

try:
    from scripts.indicators import ratio, days
    from scripts import common
except ImportError:  # esecuzione diretta
    import os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from indicators import ratio, days
    import common

STATUSES = {
    "VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI",
    "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA", "MANCANTE", "NON_APPLICABILE",
}
OUTCOMES = {"COMPLETO", "PARZIALE", "BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"}
FORBIDDEN_KEYS = {
    "threshold", "soglia", "rating", "giudizio_creditizio", "credit_rating",
    "benchmark_universale", "valutazione_creditizia",
}
KINDS = {"ratio", "days", "amount"}
ID_RE = re.compile(r"^[A-Z]{2,5}-\d{2,}$")
TOL = 1e-6


def _iso(v):
    try:
        date.fromisoformat(v)
        return True
    except (TypeError, ValueError):
        return False


def _text(v):
    return isinstance(v, str) and v.strip() != ""


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _walk(node, path, errors):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in FORBIDDEN_KEYS:
                errors.append(f"{path}.{k}: campo non ammesso (nessuna soglia, rating o giudizio creditizio)")
            _walk(v, f"{path}.{k}", errors)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk(v, f"{path}[{i}]", errors)


def _expected(ind, errors, tag):
    """Restituisce (calcolabile, valore atteso). calcolabile=False se mancano input."""
    kind, inp = ind.get("kind"), ind.get("inputs")
    if kind == "amount" or inp is None:
        return False, None
    keys = ("numerator", "denominator") if kind == "ratio" else ("balance", "turnover", "period_days")
    if not isinstance(inp, dict) or set(inp) != set(keys):
        errors.append(f"{tag}.inputs: chiavi attese {keys}")
        return False, None
    if any(inp[k] is None for k in keys):
        return False, None
    if not all(_num(inp[k]) for k in keys):
        errors.append(f"{tag}.inputs: valori numerici finiti o null (il dato mancante non è 0)")
        return False, None
    try:
        if kind == "ratio":
            return True, ratio(inp["numerator"], inp["denominator"])
        return True, days(inp["balance"], inp["turnover"], inp["period_days"])
    except ValueError as exc:
        errors.append(f"{tag}.inputs: {exc}")
        return False, None


def validate(doc):
    errors = []
    if not isinstance(doc, dict):
        return ["radice: deve essere un oggetto"]
    _walk(doc, "$", errors)

    ctx = doc.get("context")
    if not isinstance(ctx, dict):
        errors.append("context: mancante")
        ctx = {}
    for f in ("subject", "currency", "period", "perimeter"):
        if not _text(ctx.get(f)):
            errors.append(f"context.{f}: richiesto (valuta, periodo e perimetro omogenei)")
    if not _iso(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta (data del messaggio dell'utente)")
    as_of = ctx.get("as_of") if _iso(ctx.get("as_of")) else None

    results = []
    recons = doc.get("reconciliations", [])
    recon_by_id = {}
    if not isinstance(recons, list):
        errors.append("reconciliations: deve essere un elenco")
        recons = []
    for rc in recons:
        rid = rc.get("id") if isinstance(rc, dict) else None
        if not isinstance(rid, str) or rid in recon_by_id:
            errors.append("reconciliations: id mancante o duplicato")
            continue
        recon_by_id[rid] = rc
        if rc.get("status") not in STATUSES:
            errors.append(f"{rid}.status: fuori dal vocabolario comune")
        elif rc.get("status") == "CONFLITTO_FONTI":
            common.conflict_ok(rc, rid, errors)
        else:
            common.source_ok(rc.get("source"), rc.get("status"), rid, errors, as_of,
                             _text(rc.get("note")) or _text(rc.get("reason")))
        vals = [rc.get(k) for k in ("assets", "liabilities", "equity")]
        if all(_num(v) for v in vals):
            results.append(rid)
            diff = vals[0] - (vals[1] + vals[2])
            if abs(diff) > TOL and rc.get("status") == "VERIFICATO":
                errors.append(f"{rid}: attivo diverso da passivo + patrimonio netto (differenza {diff}) ma stato VERIFICATO")
            if abs(diff) > TOL and not _text(rc.get("note")):
                errors.append(f"{rid}: differenza di quadratura senza nota")
        elif rc.get("status") == "VERIFICATO":
            errors.append(f"{rid}: VERIFICATO senza i tre valori numerici")

    inds = doc.get("indicators", [])
    if not isinstance(inds, list):
        errors.append("indicators: elenco richiesto (vuoto ammesso con esito BLOCCATO_*)")
        inds = []
    seen = set()
    for n, ind in enumerate(inds):
        iid = ind.get("id") if isinstance(ind, dict) else None
        tag = iid if isinstance(iid, str) else f"indicators[{n}]"
        if not isinstance(ind, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            continue
        if not isinstance(iid, str) or not ID_RE.match(iid):
            errors.append(f"{tag}: id nel formato XX-nn (es. IND-01)")
        elif iid in seen:
            errors.append(f"{tag}: id duplicato")
        seen.add(iid)
        for f in ("name", "period", "unit", "formula"):
            if not _text(ind.get(f)):
                errors.append(f"{tag}.{f}: richiesto")
        if ind.get("kind") not in KINDS:
            errors.append(f"{tag}.kind: uno tra {sorted(KINDS)}")
        status, value = ind.get("status"), ind.get("value")
        if status not in STATUSES:
            errors.append(f"{tag}.status: fuori dal vocabolario comune")
        if value is not None and not _num(value):
            errors.append(f"{tag}.value: numero finito oppure null")
        if status == "CONFLITTO_FONTI":
            common.conflict_ok(ind, tag, errors)
        else:
            common.source_ok(ind.get("source"), status, tag, errors, as_of, _text(ind.get("reason")))

        computable, expected = _expected(ind, errors, tag)
        if computable and (expected is not None or status == "NON_APPLICABILE"):
            results.append(tag)
        if computable:
            if expected is None:
                if value is not None:
                    errors.append(f"{tag}.value: denominatore non positivo, il valore deve essere null")
                if status not in ("MANCANTE", "NON_APPLICABILE") or not _text(ind.get("reason")):
                    errors.append(f"{tag}: non calcolabile, richiesti status MANCANTE o NON_APPLICABILE e reason")
            elif value is None or abs(value - expected) > max(TOL, 1e-9 * abs(expected)):
                errors.append(f"{tag}.value: {value!r} diverso dal valore ricalcolato {expected!r}")
        else:
            inp = ind.get("inputs")
            missing = isinstance(inp, dict) and any(v is None for v in inp.values())
            if missing:
                if value is not None:
                    errors.append(f"{tag}.value: input mancanti, il valore deve essere null (non 0)")
                if status != "MANCANTE" or not _text(ind.get("reason")):
                    errors.append(f"{tag}: input mancanti, richiesti status MANCANTE e reason")
            elif ind.get("kind") != "amount" and value is not None and status != "DICHIARATO":
                errors.append(f"{tag}: valore senza input ricalcolabili, lo stato ammesso è DICHIARATO")

        name = str(ind.get("name", "")).strip().upper()
        if name == "EBITDA":
            rid = ind.get("reconciliation_id")
            if rid not in recon_by_id:
                errors.append(f"{tag}: EBITDA solo con reconciliation_id che rimanda a una riconciliazione esplicita")
            elif status == "VERIFICATO" and recon_by_id[rid].get("status") != "VERIFICATO":
                errors.append(f"{tag}: EBITDA VERIFICATO ma riconciliazione {rid} non VERIFICATO")
        if name == "DSCR":
            lab = (ind.get("inputs_labels") or {}).get("numerator")
            if not _text(lab) or "CFADS" not in lab.upper() or "EBITDA" in lab.upper():
                errors.append(f"{tag}: il numeratore del DSCR deve essere dichiarato come CFADS (non EBITDA)")

    outcome = common.outcome_ok(doc, errors, results, common.conflict_ids(doc))
    if outcome == "COMPLETO":
        common.complete_sweep(doc, errors)
    return errors


def main(argv):
    if len(argv) != 2:
        print("uso: validate_analysis.py <analisi.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}")
        return 1
    errors = validate(doc)
    for e in errors:
        print("ERRORE:", e)
    print("PASS" if not errors else f"FAIL: {len(errors)} errori")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
