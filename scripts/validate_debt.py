#!/usr/bin/env python3
"""Valida un'analisi di sostenibilità del debito (vedi financial-debt-sustainability/references/debt-template.md).

Controlla forma, ricalcolabilità e tracciabilità; non valuta la bontà dell'analisi.
Regole: dato mancante = null (mai 0 né segnaposto), indici ricalcolati con scripts/indicators.py,
denominatore non positivo = non calcolabile, VERIFICATO solo con fonte esaminata e datata,
DICHIARATO con riferimento alla fonte, DSCR con CFADS (mai EBITDA), EBITDA con riconciliazione,
COMPLETO incompatibile con perimetro ignoto, nessuna soglia, rating o giudizio creditizio.
"""
import json
import math
import re
import sys
from datetime import date

try:
    from scripts.indicators import ratio
except ImportError:  # esecuzione diretta
    import os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from indicators import ratio

STATUSES = (
    "VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI",
    "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA", "MANCANTE", "NON_APPLICABILE",
)
OUTCOMES = ("COMPLETO", "PARZIALE", "BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI")
STATUS_LIST = ", ".join(STATUSES)
OUTCOME_LIST = ", ".join(OUTCOMES)
# stati ammessi per un record privo di dato (null)
NO_DATA = ("MANCANTE", "DA_CONFERMARE", "NON_VERIFICABILE", "NON_APPLICABILE")
NO_DATA_LIST = ", ".join(NO_DATA)
FORBIDDEN_KEYS = {
    "threshold", "soglia", "rating", "credit_rating", "giudizio_creditizio", "valutazione_creditizia",
    "merito_creditizio", "creditworthiness", "sostenibile_garantito", "ammissibilita_credito",
    "ammissibilità_credito", "credit_eligibility", "eligibility", "benchmark_universale",
}
FORBIDDEN_PHRASES = ("sostenibile garantito",)
PLACEHOLDERS = {"", "n.d.", "nd", "n/a", "na", "tbd", "todo", "??", "?", "xxx", "da definire",
                "da inserire", "-", "--", "placeholder", "null", "none", "tba"}
KINDS = ("ratio", "amount")
ID_RE = re.compile(r"^[A-Z]{2,5}-\d{2,}$")
UNKNOWN_PERIMETER = {"ignoto", "non noto", "non indicato", "sconosciuto", "unknown", "da confermare"}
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
                errors.append(f"{path}.{k}: campo non ammesso (nessuna soglia, rating, giudizio di merito creditizio o ammissibilità al credito)")
            _walk(v, f"{path}.{k}", errors)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk(v, f"{path}[{i}]", errors)
    elif isinstance(node, str):
        if node.strip().lower() in PLACEHOLDERS and node != "":
            errors.append(f"{path}: segnaposto {node!r} non ammesso, il dato mancante è null")
        if any(p in node.lower() for p in FORBIDDEN_PHRASES):
            errors.append(f"{path}: formula non ammessa (nessun giudizio 'sostenibile garantito')")


def _source_ok(src, status, tag, errors):
    """VERIFICATO: ref + data ISO + examined true. DICHIARATO: ref."""
    ok_ref = isinstance(src, dict) and _text(src.get("ref"))
    if status == "VERIFICATO":
        if not (ok_ref and _iso(src.get("date")) and src.get("examined") is True):
            errors.append(f"{tag}.source: VERIFICATO richiede ref, date ISO ed examined=true (fonte esaminata e datata); "
                          "altrimenti usare DICHIARATO. Stati ammessi: " + STATUS_LIST)
    elif status == "DICHIARATO":
        if not ok_ref:
            errors.append(f"{tag}.source: DICHIARATO richiede il riferimento alla fonte (source.ref). Stati ammessi: " + STATUS_LIST)
        elif src.get("date") is not None and not _iso(src.get("date")):
            errors.append(f"{tag}.source.date: data ISO oppure null")


def _record(rec, kind, tag, nullable, errors):
    """Controlli comuni a debiti, covenant, riconciliazioni. Restituisce True se ci sono null."""
    status = rec.get("status")
    if status not in STATUSES:
        errors.append(f"{tag}.status: {status!r} fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
    for k in nullable:
        v = rec.get(k)
        if k == "maturity":
            if v is not None and not _iso(v):
                errors.append(f"{tag}.{k}: data ISO oppure null")
        elif v is not None and not _num(v):
            errors.append(f"{tag}.{k}: numero finito oppure null (il dato mancante non è 0 né un testo)")
        elif _num(v) and v < 0 and k != "contract_limit":
            errors.append(f"{tag}.{k}: valore negativo non ammesso")
    has_null = any(rec.get(k) is None for k in nullable)
    if has_null:
        if status not in NO_DATA:
            errors.append(f"{tag}: dati mancanti (null), stati ammessi: {NO_DATA_LIST} (non {status}); campo mancante non è 0")
        if not _text(rec.get("reason")):
            errors.append(f"{tag}.reason: motivo richiesto con dati mancanti")
    _source_ok(rec.get("source"), status, tag, errors)
    return has_null


def _list(doc, key, errors, required=False):
    v = doc.get(key, None if required else [])
    if not isinstance(v, list) or (required and not v):
        errors.append(f"{key}: elenco{' non vuoto' if required else ''} richiesto")
        return []
    return v


def _ids(items, key, prefix, errors):
    seen = {}
    for n, it in enumerate(items):
        if not isinstance(it, dict):
            errors.append(f"{key}[{n}]: deve essere un oggetto")
            continue
        iid = it.get("id")
        if not isinstance(iid, str) or not ID_RE.match(iid):
            errors.append(f"{key}[{n}].id: formato XX-nn (es. {prefix}-01)")
        elif iid in seen:
            errors.append(f"{iid}: id duplicato")
        else:
            seen[iid] = it
    return seen


def validate(doc):
    errors = []
    if not isinstance(doc, dict):
        return ["radice: deve essere un oggetto"]
    _walk(doc, "$", errors)

    ctx = doc.get("context")
    if not isinstance(ctx, dict):
        errors.append("context: mancante")
        ctx = {}
    for f in ("subject", "currency", "period"):
        if not _text(ctx.get(f)):
            errors.append(f"context.{f}: richiesto (valuta e periodo omogenei)")
    per = ctx.get("perimeter")
    if per is not None and not _text(per):
        errors.append("context.perimeter: testo oppure null se ignoto")
    if not _iso(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta")
    perimeter_unknown = per is None or (isinstance(per, str) and per.strip().lower() in UNKNOWN_PERIMETER)

    outcome = doc.get("outcome")
    if outcome not in OUTCOMES:
        errors.append(f"outcome: {outcome!r} non valido; esiti ammessi: {OUTCOME_LIST}")
    else:
        if outcome != "COMPLETO" and not _text(doc.get("outcome_reason")):
            errors.append(f"outcome_reason: motivo richiesto per un esito non COMPLETO (esiti: {OUTCOME_LIST})")
        if outcome == "COMPLETO" and perimeter_unknown:
            errors.append("outcome: COMPLETO incompatibile con perimetro ignoto (context.perimeter null); usare PARZIALE o BLOCCATO_DA_DATI")

    debts = _list(doc, "debts", errors)
    _ids(debts, "debts", "DEB", errors)
    for d in debts:
        if isinstance(d, dict) and isinstance(d.get("id"), str):
            if not _text(d.get("creditor")):
                errors.append(f"{d['id']}.creditor: richiesto")
            _record(d, "debt", d["id"], ("outstanding", "rate", "maturity"), errors)

    covs = _list(doc, "covenants", errors)
    _ids(covs, "covenants", "COV", errors)
    for c in covs:
        if isinstance(c, dict) and isinstance(c.get("id"), str):
            if not _text(c.get("description")):
                errors.append(f"{c['id']}.description: richiesto")
            _record(c, "covenant", c["id"], ("contract_limit",), errors)

    recs = _list(doc, "reconciliations", errors)
    recon = _ids(recs, "reconciliations", "REC", errors)
    for rid, rc in recon.items():
        if not _text(rc.get("check")):
            errors.append(f"{rid}.check: richiesto")
        if rc.get("status") not in STATUSES:
            errors.append(f"{rid}.status: {rc.get('status')!r} fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
        _source_ok(rc.get("source"), rc.get("status"), rid, errors)

    for g in _list(doc, "gaps", errors):
        if isinstance(g, dict) and g.get("status") not in STATUSES:
            errors.append(f"gaps.{g.get('id')}.status: fuori dal vocabolario; stati ammessi: {STATUS_LIST}")

    inds = _list(doc, "indicators", errors, required=True)
    byid = _ids(inds, "indicators", "IND", errors)
    for ind in inds:
        if not isinstance(ind, dict) or ind.get("id") not in byid:
            continue
        tag = ind["id"]
        for f in ("name", "period", "unit", "formula"):
            if not _text(ind.get(f)):
                errors.append(f"{tag}.{f}: richiesto")
        kind, status, value = ind.get("kind"), ind.get("status"), ind.get("value")
        if kind not in KINDS:
            errors.append(f"{tag}.kind: uno tra {', '.join(KINDS)}")
        if status not in STATUSES:
            errors.append(f"{tag}.status: {status!r} fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
        if value is not None and not _num(value):
            errors.append(f"{tag}.value: numero finito oppure null (il dato mancante non è 0 né un testo)")
        _source_ok(ind.get("source"), status, tag, errors)
        reason_ok = _text(ind.get("reason"))
        inp = ind.get("inputs")

        if kind == "ratio":
            if not isinstance(inp, dict) or set(inp) != {"numerator", "denominator"}:
                errors.append(f"{tag}.inputs: chiavi attese numerator, denominator")
            elif any(inp[k] is not None and not _num(inp[k]) for k in inp):
                errors.append(f"{tag}.inputs: valori numerici finiti o null (il dato mancante non è 0)")
            elif any(v is None for v in inp.values()):
                if value is not None:
                    errors.append(f"{tag}.value: input mancanti, il valore deve essere null (non 0)")
                if status != "MANCANTE" or not reason_ok:
                    errors.append(f"{tag}: input mancanti, richiesti status MANCANTE e reason (stati ammessi: {STATUS_LIST})")
            else:
                exp = ratio(inp["numerator"], inp["denominator"])
                if exp is None:
                    if value is not None:
                        errors.append(f"{tag}.value: denominatore non positivo, il valore deve essere null")
                    if status not in ("MANCANTE", "NON_APPLICABILE") or not reason_ok:
                        errors.append(f"{tag}: non calcolabile, richiesti status MANCANTE o NON_APPLICABILE e reason")
                elif value is None or abs(value - exp) > max(TOL, 1e-9 * abs(exp)):
                    errors.append(f"{tag}.value: {value!r} diverso dal valore ricalcolato {exp!r}")
            labels = ind.get("inputs_labels")
            labels = labels if isinstance(labels, dict) else {}
            for k in ("numerator", "denominator"):
                if not _text(labels.get(k)):
                    errors.append(f"{tag}.inputs_labels.{k}: etichetta esplicita richiesta (definizione di numeratore e denominatore)")
        elif kind == "amount":
            if inp is not None:
                errors.append(f"{tag}.inputs: per kind=amount deve essere null")
            if value is None:
                if status not in NO_DATA or not reason_ok:
                    errors.append(f"{tag}: valore null, richiesti uno stato tra {NO_DATA_LIST} e reason")
            elif status in ("MANCANTE", "NON_APPLICABILE"):
                errors.append(f"{tag}: valore presente ma stato {status}")

        name = re.sub(r"\s+", " ", str(ind.get("name", "")).strip().upper())
        labels = ind.get("inputs_labels") if isinstance(ind.get("inputs_labels"), dict) else {}
        num_lab = str(labels.get("numerator") or "").upper()
        den_lab = str(labels.get("denominator") or "").upper()
        if name == "DSCR":
            if "CFADS" not in num_lab or "EBITDA" in num_lab:
                errors.append(f"{tag}: il numeratore del DSCR deve essere dichiarato come CFADS (non EBITDA)")
        if name in ("EBITDA",) or "EBITDA" in den_lab or "EBITDA" in num_lab:
            rid = ind.get("reconciliation_id")
            if rid not in recon:
                errors.append(f"{tag}: EBITDA solo con reconciliation_id che rimanda a una riconciliazione esplicita")
            elif status == "VERIFICATO" and recon[rid].get("status") != "VERIFICATO":
                errors.append(f"{tag}: VERIFICATO ma riconciliazione {rid} non VERIFICATO")
    return errors


def main(argv):
    if len(argv) != 2:
        print("uso: validate_debt.py <analisi.json>", file=sys.stderr)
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
