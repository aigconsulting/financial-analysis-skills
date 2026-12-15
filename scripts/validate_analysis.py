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
    from scripts.indicators import ratio, days, delta, total, signed_sum
    from scripts import common
except ImportError:  # esecuzione diretta
    import os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from indicators import ratio, days, delta, total, signed_sum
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
# basi strutturate di numeratore e denominatore: il controllo su DSCR ed EBITDA usa questi campi, non le parole dell'etichetta
BASES = ("CFADS", "EBITDA", "EBIT", "RISULTATO_OPERATIVO", "SERVIZIO_DEBITO", "ONERI_FINANZIARI", "UTILE_NETTO",
         "PATRIMONIO_NETTO", "ATTIVO", "ATTIVO_CORRENTE", "PASSIVO_CORRENTE", "CREDITI_COMMERCIALI", "RICAVI",
         "SCORTE", "COSTO_VENDUTO", "DEBITI_COMMERCIALI", "ACQUISTI", "DEBITO_LORDO", "DEBITO_NETTO", "ALTRO")
MERIT_PATTERNS = [re.compile(p) for p in (
    r"\bmerito (di credito|creditizio) (è |e' |risulta )?(buono|positivo|negativo|adeguato|solido|debole)",
    r"\b(siete|sei|è|e'|non è|risulta) (finanziabil\w+|bancabil\w+)",
    r"\b(roe|roa|dscr|ebitda|indice|valore|rapporto)\s+(è |e' |risulta )?(buon\w+|cattiv\w+|ottim\w+|scars\w+|sano|sana|adeguat\w+|sostenibil\w+)\b",
)]
WHAT = "nessuna soglia, rating, giudizio creditizio o conclusione di merito"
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


def _close(a, b):
    return abs(a - b) <= max(TOL, 1e-9 * abs(b))


def _recon(rc, rid, errors, results, as_of):
    """Quadratura attivo = passivo + PN (con passivo e PN separati o con il solo totale aggregato) e controllo per
    componenti (es. EBITDA = risultato operativo + ammortamenti + svalutazioni). Calcoli con scripts/indicators.py."""
    a, l, e, lpe = (rc.get(k) for k in ("assets", "liabilities", "equity", "liabilities_plus_equity"))
    for k, v in (("assets", a), ("liabilities", l), ("equity", e), ("liabilities_plus_equity", lpe), ("difference", rc.get("difference"))):
        if v is not None and not _num(v):
            errors.append(f"{rid}.{k}: numero finito oppure null")
            return
    if _num(l) and _num(e):
        known = total([l, e])
        if lpe is not None and not _close(lpe, known):
            errors.append(f"{rid}.liabilities_plus_equity: {lpe!r} diverso da passivo + patrimonio netto {known!r} (motore: total)")
    else:
        known = lpe if _num(lpe) else None  # un solo addendo noto: nessuna somma parziale
    comps = rc.get("components")
    if comps is not None:
        _components(rc, rid, comps, errors, results, as_of)
    if _num(a) and known is not None:
        results.append(rid)
        diff = delta(a, known)
        if rc.get("difference") is not None and not _close(rc["difference"], diff):
            errors.append(f"{rid}.difference: {rc['difference']!r} diverso dalla differenza ricalcolata {diff!r} (motore: delta)")
        if abs(diff) > TOL and rc.get("status") == "VERIFICATO":
            errors.append(f"{rid}: attivo diverso da passivo + patrimonio netto (differenza {diff}) ma stato VERIFICATO")
        if abs(diff) > TOL and not _text(rc.get("note")):
            errors.append(f"{rid}: differenza di quadratura senza nota")
    else:
        if rc.get("difference") is not None:
            errors.append(f"{rid}.difference: null quando attivo o passivo + patrimonio netto non sono noti (nessuna differenza dedotta)")
        if comps is None and rc.get("status") == "VERIFICATO":
            errors.append(f"{rid}: VERIFICATO senza attivo e passivo + patrimonio netto numerici")


def _components(rc, rid, comps, errors, results, as_of):
    if not isinstance(comps, list) or not comps:
        errors.append(f"{rid}.components: elenco non vuoto di {{label, sign, amount, status, source}} oppure assente")
        return
    terms, complete = [], True
    for i, c in enumerate(comps):
        t = f"{rid}.components[{i}]"
        if not isinstance(c, dict):
            errors.append(f"{t}: deve essere un oggetto"); complete = False; continue
        if not _text(c.get("label")):
            errors.append(f"{t}.label: richiesto")
        if c.get("sign") not in (1, -1) or isinstance(c.get("sign"), bool):
            errors.append(f"{t}.sign: +1 o -1")
            complete = False
        usable = common.amount_record_ok(c, t, errors, as_of)
        if usable and c.get("sign") in (1, -1) and not c.get("indicative"):
            terms.append((c["sign"], c["amount"]))
        else:
            complete = False
    tot = rc.get("total")
    if complete:
        exp = signed_sum(terms)
        results.append(rid)
        if not _num(tot) or not _close(tot, exp):
            errors.append(f"{rid}.total: {tot!r} diverso dalla somma algebrica delle componenti {exp!r} (motore: signed_sum)")
        declared = rc.get("declared_total")
        if _num(declared) and not _close(declared, exp) and rc.get("status") == "VERIFICATO":
            errors.append(f"{rid}: totale dichiarato {declared!r} diverso dalla somma {exp!r} ma stato VERIFICATO")
    elif tot is not None:
        errors.append(f"{rid}.total: componenti mancanti o non utilizzabili, il totale deve essere null (non 0)")
    if rc.get("declared_total") is not None and not _num(rc.get("declared_total")):
        errors.append(f"{rid}.declared_total: numero finito oppure null")


def _adjustments(doc, errors, as_of):
    adj = common.listed(doc, "adjustments", errors)
    seen = common.ids(adj, "adjustments", "ADJ", errors)
    for aid, a in seen.items():
        for f in ("nature", "description"):
            if not _text(a.get(f)):
                errors.append(f"{aid}.{f}: richiesto (natura dichiarata dall'utente o letta nel documento)")
        common.amount_record_ok(a, aid, errors, as_of)
        if a.get("tax_effect") is not None and not _num(a.get("tax_effect")):
            errors.append(f"{aid}.tax_effect: numero finito oppure null (mai dedotto)")
        if a.get("currency") is not None and not (isinstance(a["currency"], str) and common.CURRENCY_CODE_RE.match(a["currency"])):
            errors.append(f"{aid}.currency: codice a tre lettere oppure null")


def validate(doc):
    errors = []
    if not isinstance(doc, dict):
        return ["radice: deve essere un oggetto"]
    common.scan(doc, errors, FORBIDDEN_KEYS, MERIT_PATTERNS, WHAT, units=True)
    common.refused_ok(doc, errors)

    ctx = doc.get("context")
    if not isinstance(ctx, dict):
        errors.append("context: mancante")
        ctx = {}
    for f in ("subject", "currency", "period", "perimeter"):
        if f not in ctx or (ctx.get(f) is not None and not _text(ctx.get(f))):
            errors.append(f"context.{f}: testo oppure null se l'utente non lo ha indicato (mai un segnaposto né un valore dedotto)")
    ctx_unknown = [f for f in ("subject", "currency", "period", "perimeter") if ctx.get(f) is None]
    if not _iso(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta (data del messaggio dell'utente)")
    as_of = ctx.get("as_of") if _iso(ctx.get("as_of")) else None
    common.context_ok(ctx, errors, ("subject", "period", "perimeter"))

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
        _recon(rc, rid, errors, results, as_of)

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
        for f in ("name", "formula"):
            if not _text(ind.get(f)):
                errors.append(f"{tag}.{f}: richiesto")
        if "period" not in ind or (ind.get("period") is not None and not _text(ind.get("period"))):
            errors.append(f"{tag}.period: periodo oppure null se l'utente non lo ha indicato (mai un segnaposto)")
        elif ind.get("period") is None and not _text(ind.get("reason")):
            errors.append(f"{tag}.reason: periodo null, motivo richiesto")
        if ind.get("unit") is None and ind.get("kind") == "amount":
            if not _text(ind.get("reason")):
                errors.append(f"{tag}.reason: unità (valuta) null, motivo richiesto")
        elif not _text(ind.get("unit")):
            errors.append(f"{tag}.unit: richiesto")
        elif ctx.get("currency") is None and ind.get("kind") == "amount" and common.CURRENCY_CODE_RE.match(ind["unit"].strip()):
            errors.append(f"{tag}.unit: valuta del contesto null, la valuta {ind['unit'].strip()} non si deduce")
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
                if status != "NON_APPLICABILE" or not _text(ind.get("reason")):
                    errors.append(f"{tag}: denominatore non positivo con input noti: non calcolabile, richiesti stato "
                                  "NON_APPLICABILE e reason (MANCANTE solo se manca un input)")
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
            elif ind.get("kind") != "amount" and value is not None:
                errors.append(f"{tag}.value: valore senza input ricalcolabili; un valore riportato da altri va in "
                              "declared_value (stato DICHIARATO), value resta null")
            if ind.get("kind") == "amount":
                if value is None and (status not in common.NO_DATA + ("CONFLITTO_FONTI",) or not _text(ind.get("reason"))):
                    errors.append(f"{tag}: importo null, richiesti uno stato tra {common.NO_DATA_LIST} e reason")
                elif value is not None and status in ("MANCANTE", "NON_APPLICABILE", "CONFLITTO_FONTI"):
                    errors.append(f"{tag}: importo presente ma stato {status}")

        common.declared_value_ok(ind.get("declared_value"), tag, errors)

        name = str(ind.get("name", "")).strip().upper()
        nb, db = ind.get("numerator_basis"), ind.get("denominator_basis")
        for k, b in (("numerator_basis", nb), ("denominator_basis", db)):
            if b is not None and b not in BASES:
                errors.append(f"{tag}.{k}: tipo strutturato, uno tra {', '.join(BASES)}")
        if name == "EBITDA" or "EBITDA" in (nb, db):
            rid = ind.get("reconciliation_id")
            if rid not in recon_by_id:
                errors.append(f"{tag}: EBITDA solo con reconciliation_id che rimanda a una riconciliazione esplicita")
            elif status == "VERIFICATO" and recon_by_id[rid].get("status") != "VERIFICATO":
                errors.append(f"{tag}: EBITDA VERIFICATO ma riconciliazione {rid} non VERIFICATO")
        if name == "DSCR" and nb != "CFADS":
            errors.append(f"{tag}: il numeratore del DSCR deve avere numerator_basis CFADS (non EBITDA né altro); "
                          "il CFADS non si ricava dall'EBITDA. L'etichetta può citare l'EBITDA per escluderlo")

    _adjustments(doc, errors, as_of)
    outcome = common.outcome_ok(doc, errors, results, common.conflict_ids(doc))
    if outcome == "COMPLETO":
        if ctx_unknown:
            errors.append(f"outcome: COMPLETO incompatibile con contesto incompleto (null: {', '.join(ctx_unknown)}); usare PARZIALE o BLOCCATO_DA_DATI")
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
