#!/usr/bin/env python3
"""Valida un'analisi di sostenibilità del debito (vedi financial-debt-sustainability/references/debt-template.md).

Controlla forma, ricalcolabilità e tracciabilità; non valuta la bontà dell'analisi.
Regole: dato mancante = null (mai 0 né segnaposto), indici ricalcolati con scripts/indicators.py,
denominatore non positivo = non calcolabile, VERIFICATO solo con fonte esaminata e datata,
DICHIARATO con riferimento alla fonte, DSCR con CFADS (mai EBITDA), EBITDA con riconciliazione,
COMPLETO solo con perimetro noto, scadenziario esaminato (tutti i debiti VERIFICATO, in valuta del contesto,
senza importi indicativi), covenant confermati, nessuna lacuna aperta; nessuna soglia, rating o giudizio creditizio.
Il tipo di numeratore/denominatore è un campo strutturato (numerator_basis, denominator_basis), non il testo dell'etichetta.
Un valore dichiarato non calcolato sta in declared_value (stato DICHIARATO), mai in value.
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
                "da inserire", "-", "--", "placeholder", "null", "none", "tba", "n.a.", "n/d",
                "non indicato", "non indicata", "non noto", "non nota", "non fornito", "non fornita",
                "non specificato", "non specificata", "non disponibile", "sconosciuto", "sconosciuta",
                "ignoto", "ignota", "unknown", "da confermare"}
KINDS = ("ratio", "amount")
BASES = ("CFADS", "EBITDA", "EBIT", "ONERI_FINANZIARI", "SERVIZIO_DEBITO", "DEBITO_LORDO", "DEBITO_NETTO", "ALTRO")
BASES_LIST = ", ".join(BASES)
CURRENCY_CODE_RE = re.compile(r"^[A-Z]{3}$")
INDICATIVE_STATUSES = ("DICHIARATO", "IPOTESI", "DA_CONFERMARE")
COVENANT_OK = ("VERIFICATO", "DICHIARATO", "NON_APPLICABILE")
OPEN_GAP = ("MANCANTE", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI")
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


def _record(rec, kind, tag, nullable, errors, extra_indicative=()):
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
    ind_fields = rec.get("indicative")
    allowed_null = NO_DATA
    if ind_fields is not None:
        if (not isinstance(ind_fields, list) or not ind_fields
                or any(f not in nullable + tuple(extra_indicative) for f in ind_fields)
                or any(rec.get(f) is None for f in ind_fields)):
            errors.append(f"{tag}.indicative: elenco di campi valorizzati tra {', '.join(nullable + tuple(extra_indicative))} (importo dato a voce, es. 'circa')")
        elif status not in INDICATIVE_STATUSES:
            errors.append(f"{tag}: valore indicativo registrabile solo con stato {', '.join(INDICATIVE_STATUSES)} (non {status}), mai come calcolo")
        else:
            allowed_null = NO_DATA + INDICATIVE_STATUSES
    if has_null:
        if status not in allowed_null:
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
        if f not in ctx or (ctx.get(f) is not None and not _text(ctx.get(f))):
            errors.append(f"context.{f}: testo oppure null se l'utente non lo ha indicato (mai un segnaposto né un valore dedotto)")
    ctx_unknown = [f for f in ("subject", "currency", "period") if ctx.get(f) is None]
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
        if outcome == "COMPLETO" and ctx_unknown:
            errors.append(f"outcome: COMPLETO incompatibile con contesto incompleto (null: {', '.join(ctx_unknown)}); usare PARZIALE o BLOCCATO_DA_DATI")

    debts = _list(doc, "debts", errors)
    _ids(debts, "debts", "DEB", errors)
    for d in debts:
        if isinstance(d, dict) and isinstance(d.get("id"), str):
            if "creditor" not in d or (d.get("creditor") is not None and not _text(d.get("creditor"))):
                errors.append(f"{d['id']}.creditor: nome del creditore oppure null se non indicato dall'utente (mai un segnaposto)")
            elif d.get("creditor") is None and not _text(d.get("reason")):
                errors.append(f"{d['id']}.reason: creditore null, motivo richiesto")
            ty = d.get("term_years")
            if ty is not None and (not _num(ty) or ty <= 0):
                errors.append(f"{d['id']}.term_years: durata in anni (numero positivo) oppure null; la scadenza `maturity` resta una data ISO")
            _record(d, "debt", d["id"], ("outstanding", "rate", "maturity"), errors, extra_indicative=("term_years",))
            cur = d.get("currency")
            if "currency" not in d or (cur is not None and not _text(cur)):
                errors.append(f"{d['id']}.currency: richiesta (valuta dello strumento) oppure null se non indicata")
            elif cur is None or cur.strip().upper() != str(ctx.get("currency") or "").strip().upper():
                if not _text(d.get("reason")):
                    errors.append(f"{d['id']}.reason: valuta diversa dal contesto o ignota, motivo richiesto (non omogenea: nessuna somma né confronto senza cambio documentato)")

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

    if outcome == "COMPLETO":
        cur_ctx = str(ctx.get("currency") or "").strip().upper()
        dd = [d for d in debts if isinstance(d, dict)]
        if not dd:
            errors.append("outcome: COMPLETO richiede uno scadenziario esaminato (nessun debito registrato)")
        for d in dd:
            if d.get("status") != "VERIFICATO":
                errors.append(f"outcome: COMPLETO richiede scadenziario esaminato, {d.get('id')} è {d.get('status')} (serve VERIFICATO con fonte esaminata)")
            if d.get("indicative"):
                errors.append(f"outcome: COMPLETO incompatibile con importi indicativi ({d.get('id')})")
            if d.get("creditor") is None:
                errors.append(f"outcome: COMPLETO incompatibile con creditore non indicato ({d.get('id')})")
            if str(d.get("currency") or "").strip().upper() != cur_ctx:
                errors.append(f"outcome: COMPLETO incompatibile con valuta non omogenea o ignota ({d.get('id')})")
        for c in covs:
            if isinstance(c, dict) and (c.get("status") not in COVENANT_OK or (c.get("status") != "NON_APPLICABILE" and c.get("contract_limit") is None)):
                errors.append(f"outcome: COMPLETO incompatibile con covenant non confermato ({c.get('id')}: {c.get('status')}, limite contrattuale richiesto)")
        for g in doc.get("gaps") or []:
            if isinstance(g, dict) and g.get("status") in OPEN_GAP:
                errors.append(f"outcome: COMPLETO incompatibile con lacune aperte ({g.get('id')}: {g.get('status')})")
        for rc in recon.values():
            if rc.get("status") in OPEN_GAP:
                errors.append(f"outcome: COMPLETO incompatibile con riconciliazione non confermata ({rc.get('id')}: {rc.get('status')})")

    inds = _list(doc, "indicators", errors, required=True)
    byid = _ids(inds, "indicators", "IND", errors)
    for ind in inds:
        if not isinstance(ind, dict) or ind.get("id") not in byid:
            continue
        tag = ind["id"]
        for f in ("name", "unit", "formula"):
            if not _text(ind.get(f)):
                errors.append(f"{tag}.{f}: richiesto")
        if "period" not in ind or (ind.get("period") is not None and not _text(ind.get("period"))):
            errors.append(f"{tag}.period: periodo oppure null se l'utente non lo ha indicato (mai un segnaposto)")
        elif ind.get("period") is None and not _text(ind.get("reason")):
            errors.append(f"{tag}.reason: periodo null, motivo richiesto")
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
                if ind.get(f"{k}_basis") not in BASES:
                    errors.append(f"{tag}.{k}_basis: tipo strutturato richiesto, uno tra {BASES_LIST}")
        elif kind == "amount":
            if inp is not None:
                errors.append(f"{tag}.inputs: per kind=amount deve essere null")
            if value is None:
                if status not in NO_DATA or not reason_ok:
                    errors.append(f"{tag}: valore null, richiesti uno stato tra {NO_DATA_LIST} e reason")
            elif status in ("MANCANTE", "NON_APPLICABILE"):
                errors.append(f"{tag}: valore presente ma stato {status}")

        name = re.sub(r"\s+", " ", str(ind.get("name", "")).strip().upper())
        nb, db = ind.get("numerator_basis"), ind.get("denominator_basis")
        if name == "DSCR" and kind == "ratio" and nb != "CFADS":
            errors.append(f"{tag}: il numeratore del DSCR deve avere numerator_basis CFADS (non EBITDA né altro); il CFADS non si ricava dall'EBITDA")
        if name == "EBITDA" or ind.get("basis") == "EBITDA" or "EBITDA" in (nb, db):
            rid = ind.get("reconciliation_id")
            if rid not in recon:
                errors.append(f"{tag}: EBITDA solo con reconciliation_id che rimanda a una riconciliazione esplicita (anche con stato MANCANTE)")
            elif status == "VERIFICATO" and recon[rid].get("status") != "VERIFICATO":
                errors.append(f"{tag}: VERIFICATO ma riconciliazione {rid} non VERIFICATO")

        dv = ind.get("declared_value")
        if dv is not None:
            if not isinstance(dv, dict) or not _num(dv.get("value")):
                errors.append(f"{tag}.declared_value: oggetto con value numerico, status DICHIARATO e source.ref (valore dichiarato, non calcolato)")
            else:
                if dv.get("status") != "DICHIARATO":
                    errors.append(f"{tag}.declared_value.status: solo DICHIARATO (un valore dichiarato non è mai VERIFICATO né calcolato)")
                dsrc = dv.get("source")
                if not (isinstance(dsrc, dict) and _text(dsrc.get("ref"))):
                    errors.append(f"{tag}.declared_value.source: riferimento (messaggio/data) richiesto")
                elif dsrc.get("date") is not None and not _iso(dsrc.get("date")):
                    errors.append(f"{tag}.declared_value.source.date: data ISO oppure null")
                if dsrc is not None and isinstance(dsrc, dict) and dsrc.get("examined") is True:
                    errors.append(f"{tag}.declared_value.source.examined: deve essere false (dichiarazione non esaminata)")
    if outcome == "BLOCCATO_DA_DATI":
        for ind in inds:
            if isinstance(ind, dict) and ind.get("kind") == "ratio" and ind.get("value") is not None:
                errors.append(f"outcome: BLOCCATO_DA_DATI incompatibile con l'indicatore {ind.get('id')} calcolato; con almeno un indicatore calcolabile l'esito è PARZIALE")
    if ctx.get("currency") is None:
        for ind in inds:
            if (isinstance(ind, dict) and ind.get("kind") == "amount" and ind.get("value") is not None
                    and isinstance(ind.get("unit"), str) and CURRENCY_CODE_RE.match(ind["unit"].strip())):
                errors.append(f"{ind.get('id')}.unit: valuta del contesto null, la valuta {ind['unit'].strip()} non si deduce; l'utente deve dichiararla (poi context.currency)")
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
