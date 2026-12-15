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
    from scripts.indicators import ratio, sum_same_currency
    from scripts import common
except ImportError:  # esecuzione diretta
    import os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from indicators import ratio, sum_same_currency
    import common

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
# forme di giudizio creditizio (oltre a common.COMMON_MERIT)
MERIT_PATTERNS = [re.compile(p) for p in (
    r"\b(siete|sei|è|e'|non è|risulta) (finanziabil\w+|bancabil\w+|merite\w+ di credito)",
    r"\bmerito (di credito|creditizio) (è |e' |risulta )?(buono|positivo|negativo|adeguato|solido|debole)",
    r"\b(dscr|leva|debito)\s+(è |e' |risulta )?(sostenibil\w+|sufficient\w+|insufficient\w+|adeguat\w+|buon\w+)",
)]
WHAT = "nessuna soglia, rating, giudizio di merito creditizio o ammissibilità al credito"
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
COVENANT_OK = ("VERIFICATO", "NON_APPLICABILE")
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



def _source_ok(src, status, tag, errors, as_of=None, rec=None):
    """Regole comuni (scripts/common.py): VERIFICATO con documento esaminato e datato non dopo as_of; DICHIARATO con ref
    (data null ammessa con motivo); DECISIONE_APPROVATA con ref e data dell'atto di approvazione."""
    reason_ok = rec is None or _text(rec.get("reason")) or _text(rec.get("note"))
    common.source_ok(src, status, tag, errors, as_of, reason_ok)


def _record(rec, kind, tag, nullable, errors, extra_indicative=(), as_of=None):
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
    mp = rec.get("maturity_period")
    if mp is not None and (not isinstance(mp, str) or common.period_end(mp) is None):
        errors.append(f"{tag}.maturity_period: YYYY o YYYY-MM (scadenza data solo come anno o mese) oppure null")
        mp = None
    elif mp is not None and _iso(rec.get("maturity")) and not rec["maturity"].startswith(mp):
        errors.append(f"{tag}.maturity_period: {mp} incoerente con maturity {rec['maturity']}")
    # una scadenza data solo come anno o mese («fino al 2031», «settembre 2027») sta in maturity_period: non è un dato mancante
    has_null = any(rec.get(k) is None and not (k == "maturity" and mp is not None) for k in nullable)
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
        if status not in allowed_null + ("CONFLITTO_FONTI",):
            errors.append(f"{tag}: dati mancanti (null), stati ammessi: {NO_DATA_LIST} (non {status}); campo mancante non è 0")
        if not _text(rec.get("reason")):
            errors.append(f"{tag}.reason: motivo richiesto con dati mancanti")
    if status == "CONFLITTO_FONTI":
        common.conflict_ok(rec, tag, errors)
    else:
        _source_ok(rec.get("source"), status, tag, errors, as_of, rec)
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


def _total(t, tid, debt_by_id, errors, results):
    """Totale del debito residuo su un elenco di DEB-nn, ricalcolato con sum_same_currency: stessa valuta dichiarata,
    importi noti e non indicativi; altrimenti value null (mai una somma parziale)."""
    ids_ = t.get("debt_ids")
    if not isinstance(ids_, list) or not ids_ or any(i not in debt_by_id for i in ids_):
        errors.append(f"{tid}.debt_ids: elenco non vuoto di DEB-nn esistenti")
        return
    if t.get("status") not in STATUSES:
        errors.append(f"{tid}.status: fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
    items, reasons, ranks = [], [], []
    for i in ids_:
        d = debt_by_id[i]
        if not _num(d.get("outstanding")) or d.get("indicative") or d.get("status") not in common.RANK:
            reasons.append(f"{i} senza capitale residuo utilizzabile")
        elif not _text(d.get("currency")):
            reasons.append(f"{i} senza valuta dichiarata")
        else:
            items.append((d["outstanding"], d["currency"]))
            ranks.append(common.RANK[d["status"]])
    exp = None
    if not reasons:
        try:
            exp, cur = sum_same_currency(items)
        except ValueError:
            reasons.append("valute diverse: nessuna somma senza cambio documentato")
    if exp is None:
        if t.get("value") is not None:
            errors.append(f"{tid}.value: totale non calcolabile ({'; '.join(reasons)}), deve essere null (mai una somma parziale)")
        if t.get("status") not in NO_DATA or not _text(t.get("reason")):
            errors.append(f"{tid}: totale non calcolabile, richiesti uno stato tra {NO_DATA_LIST} e reason")
        return
    results.append(tid)
    if not _num(t.get("value")) or abs(t["value"] - exp) > max(TOL, 1e-9 * abs(exp)):
        errors.append(f"{tid}.value: {t.get('value')!r} diverso dal totale ricalcolato {exp!r} (motore: sum_same_currency)")
    if str(t.get("currency") or "").strip().upper() != cur:
        errors.append(f"{tid}.currency: {cur} (valuta comune dei debiti sommati)")
    want = common.RANK_NAME[min(ranks)]
    if t.get("status") != want:
        errors.append(f"{tid}.status: {t.get('status')!r}, atteso {want} (stato del debito più debole)")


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
    for f in ("subject", "currency", "period"):
        if f not in ctx or (ctx.get(f) is not None and not _text(ctx.get(f))):
            errors.append(f"context.{f}: testo oppure null se l'utente non lo ha indicato (mai un segnaposto né un valore dedotto)")
    ctx_unknown = [f for f in ("subject", "currency", "period") if ctx.get(f) is None]
    per = ctx.get("perimeter")
    if per is not None and not _text(per):
        errors.append("context.perimeter: testo oppure null se ignoto")
    if not _iso(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta (data del messaggio dell'utente)")
    as_of = ctx.get("as_of") if _iso(ctx.get("as_of")) else None
    common.context_ok(ctx, errors, ("subject", "period", "perimeter"))
    perimeter_unknown = per is None or (isinstance(per, str) and per.strip().lower() in UNKNOWN_PERIMETER)

    outcome = doc.get("outcome")
    if outcome in OUTCOMES:
        if outcome == "COMPLETO" and perimeter_unknown:
            errors.append("outcome: COMPLETO incompatibile con perimetro ignoto (context.perimeter null); usare PARZIALE o BLOCCATO_DA_DATI")
        if outcome == "COMPLETO" and ctx_unknown:
            errors.append(f"outcome: COMPLETO incompatibile con contesto incompleto (null: {', '.join(ctx_unknown)}); usare PARZIALE o BLOCCATO_DA_DATI")

    results = []
    debts = _list(doc, "debts", errors)
    _ids(debts, "debts", "DEB", errors)
    for d in debts:
        if isinstance(d, dict) and isinstance(d.get("id"), str):
            if "creditor" not in d or (d.get("creditor") is not None and not _text(d.get("creditor"))):
                errors.append(f"{d['id']}.creditor: nome del creditore oppure null se non indicato dall'utente (mai un segnaposto)")
            elif d.get("creditor") is None and not _text(d.get("reason")):
                errors.append(f"{d['id']}.reason: creditore null, motivo richiesto")
            ag = d.get("aggregate")
            if ag is not None and not isinstance(ag, bool):
                errors.append(f"{d['id']}.aggregate: true/false oppure assente (debito comunicato solo in aggregato)")
            elif ag is True and d.get("creditor") is not None:
                errors.append(f"{d['id']}.aggregate: un debito aggregato non ha un unico creditore (creditor null con reason)")
            ty = d.get("term_years")
            if ty is not None and (not _num(ty) or ty <= 0):
                errors.append(f"{d['id']}.term_years: durata in anni (numero positivo) oppure null; la scadenza `maturity` resta una data ISO")
            _record(d, "debt", d["id"], ("outstanding", "rate", "maturity"), errors, extra_indicative=("term_years",), as_of=as_of)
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
            _record(c, "covenant", c["id"], ("contract_limit",), errors, as_of=as_of)

    recs = _list(doc, "reconciliations", errors)
    recon = _ids(recs, "reconciliations", "REC", errors)
    for rid, rc in recon.items():
        if not _text(rc.get("check")):
            errors.append(f"{rid}.check: richiesto")
        if rc.get("status") not in STATUSES:
            errors.append(f"{rid}.status: {rc.get('status')!r} fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
        if rc.get("status") == "CONFLITTO_FONTI":
            common.conflict_ok(rc, rid, errors)
        else:
            _source_ok(rc.get("source"), rc.get("status"), rid, errors, as_of, rc)

    planned = _list(doc, "planned_debts", errors)
    for pid, p in _ids(planned, "planned_debts", "PDB", errors).items():
        if not _text(p.get("description")):
            errors.append(f"{pid}.description: richiesto (finanziamento ipotizzato come descritto dall'utente)")
        if p.get("status") != "IPOTESI":
            errors.append(f"{pid}.status: un finanziamento ipotizzato è sempre IPOTESI (non {p.get('status')}); "
                          "non entra nello scadenziario, nei totali né negli indicatori sul debito esistente")
        for k in ("amount", "rate"):
            if p.get(k) is not None and (not _num(p.get(k)) or p[k] < 0):
                errors.append(f"{pid}.{k}: numero non negativo oppure null")
        if p.get("amount") is None and not _text(p.get("reason")):
            errors.append(f"{pid}.reason: importo null, motivo richiesto")
        mp = p.get("maturity_period")
        if mp is not None and common.period_end(mp) is None:
            errors.append(f"{pid}.maturity_period: YYYY o YYYY-MM oppure null")
        cur = p.get("currency")
        if cur is not None and not (isinstance(cur, str) and CURRENCY_CODE_RE.match(cur)):
            errors.append(f"{pid}.currency: codice a tre lettere oppure null")
        _source_ok(p.get("source"), "DICHIARATO", pid, errors, as_of, p)

    debt_by_id = {d["id"]: d for d in debts if isinstance(d, dict) and isinstance(d.get("id"), str)}
    totals = _list(doc, "totals", errors)
    for tid, t in _ids(totals, "totals", "TOT", errors).items():
        _total(t, tid, debt_by_id, errors, results)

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
            if d.get("aggregate") is True:
                errors.append(f"outcome: COMPLETO incompatibile con debito comunicato solo in aggregato ({d.get('id')})")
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

    inds = _list(doc, "indicators", errors)
    byid = _ids(inds, "indicators", "IND", errors)
    for ind in inds:
        if not isinstance(ind, dict) or ind.get("id") not in byid:
            continue
        tag = ind["id"]
        for f in ("name", "unit", "formula"):
            if f == "unit" and ind.get("kind") == "amount" and ind.get("unit") is None:
                if not _text(ind.get("reason")):
                    errors.append(f"{tag}.reason: unità (valuta) null, motivo richiesto")
            elif not _text(ind.get(f)):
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
        if status == "CONFLITTO_FONTI":
            common.conflict_ok(ind, tag, errors)
        else:
            _source_ok(ind.get("source"), status, tag, errors, as_of, ind)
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
                if exp is not None or status == "NON_APPLICABILE":
                    results.append(tag)
                if exp is None:
                    if value is not None:
                        errors.append(f"{tag}.value: denominatore non positivo, il valore deve essere null")
                    if status != "NON_APPLICABILE" or not reason_ok:
                        errors.append(f"{tag}: denominatore non positivo con input noti: non calcolabile, richiesti stato "
                                      "NON_APPLICABILE e reason (MANCANTE solo se manca un input)")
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
            if ind.get("basis") is not None and ind.get("basis") not in BASES:
                errors.append(f"{tag}.basis: tipo strutturato dell'importo, uno tra {BASES_LIST}")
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

        common.declared_value_ok(ind.get("declared_value"), tag, errors)
    common.outcome_ok(doc, errors, results, common.conflict_ids(doc))
    if outcome == "COMPLETO":
        # i finanziamenti ipotizzati (sempre IPOTESI) non sono dati essenziali del debito esistente
        common.complete_sweep(doc, errors, exempt={p.get("id") for p in planned if isinstance(p, dict)})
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
