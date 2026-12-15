#!/usr/bin/env python3
"""Valida una scheda di piano economico finanziario (vedi financial-business-plan-designer/references/bizplan-template.md).

Controlla forma, ricalcolabilità e tracciabilità; non valuta la bontà, la fattibilità o la bancabilità del piano.
Regole: dato mancante = null (mai 0 né segnaposto, il rifiuto vale solo per l'intero valore del campo);
ipotesi distinte per categoria (volumi, prezzi, costi, CAPEX, ammortamenti, circolante, finanziamenti, imposte),
ciascuna con natura (dato, ipotesi, obiettivo): un obiettivo commerciale resta IPOTESI, mai DICHIARATO né VERIFICATO;
voci di conto economico, stato patrimoniale e rendiconto per periodo; le riconciliazioni (risultato netto,
quadratura patrimoniale, cassa) sono ricalcolate dalle voci referenziate, nella valuta del contesto e nello stesso periodo;
un ricavo con volumi e prezzi referenziati è ricalcolato (volume x prezzo); una voce di periodo successivo alla data di
riferimento è previsione (IPOTESI); VERIFICATO solo con fonte esaminata e datata; DICHIARATO con riferimento;
CONFLITTO_FONTI solo con due fonti documentali distinte e valore null; COMPLETO solo con contesto noto, tutte le categorie
di ipotesi coperte, voci storiche VERIFICATE, previsioni IPOTESI collegate alle ipotesi, riconciliazioni quadrate e nessuna
lacuna aperta; nessuna soglia, garanzia, rating, parere o conclusione di merito nei campi di output.
"""
import json
import math
import re
import sys
from datetime import date

try:
    from scripts.indicators import product, signed_sum
    from scripts import common
except ImportError:  # esecuzione diretta
    import os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from indicators import product, signed_sum
    import common

STATUSES = (
    "VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI",
    "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA", "MANCANTE", "NON_APPLICABILE",
)
OUTCOMES = ("COMPLETO", "PARZIALE", "BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI")
STATUS_LIST = ", ".join(STATUSES)
OUTCOME_LIST = ", ".join(OUTCOMES)
NO_DATA = ("MANCANTE", "DA_CONFERMARE", "NON_VERIFICABILE", "NON_APPLICABILE")
NO_DATA_LIST = ", ".join(NO_DATA)
USABLE = ("VERIFICATO", "DICHIARATO", "IPOTESI")
RANK = {"IPOTESI": 0, "DICHIARATO": 1, "VERIFICATO": 2}
RANK_NAME = {0: "IPOTESI", 1: "DICHIARATO", 2: "VERIFICATO"}
OPEN_GAP = ("MANCANTE", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI")
INDICATIVE_STATUSES = ("DICHIARATO", "IPOTESI", "DA_CONFERMARE")
KINDS = ("dato", "ipotesi", "obiettivo")
KIND_STATUSES = {
    "dato": ("VERIFICATO", "DICHIARATO", "CONFLITTO_FONTI", "NON_APPLICABILE") + NO_DATA,
    "ipotesi": ("IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA") + NO_DATA,
    "obiettivo": ("IPOTESI", "PROPOSTA") + NO_DATA,
}
ASSUMPTION_CATEGORIES = ("RICAVI_VOLUMI", "RICAVI_PREZZI", "RICAVI_TOTALI", "COSTI_VARIABILI", "COSTI_FISSI", "CAPEX",
                         "AMMORTAMENTI", "CAPITALE_CIRCOLANTE", "FINANZIAMENTI", "ONERI_FINANZIARI", "IMPOSTE", "ALTRO")
# per COMPLETO: ricavi come volumi e prezzi oppure come totale dichiarato; oneri finanziari facoltativi
REVENUE_CATEGORIES = ("RICAVI_VOLUMI", "RICAVI_PREZZI")
OPTIONAL_CATEGORIES = ("ALTRO", "ONERI_FINANZIARI", "RICAVI_TOTALI") + REVENUE_CATEGORIES
REQUIRED_CATEGORIES = tuple(c for c in ASSUMPTION_CATEGORIES if c not in OPTIONAL_CATEGORIES)
ITEMS = {
    "CE": ("RICAVI", "COSTI_VARIABILI", "COSTI_FISSI", "AMMORTAMENTI", "ONERI_FINANZIARI", "IMPOSTE",
           "ALTRI_COMPONENTI", "RISULTATO_NETTO"),
    "SP": ("ATTIVO_TOTALE", "PASSIVO_TOTALE", "PATRIMONIO_NETTO"),
    "RF": ("CASSA_INIZIALE", "FLUSSO_NETTO", "CASSA_FINALE"),
}
NON_NEGATIVE = ("RICAVI", "COSTI_VARIABILI", "COSTI_FISSI", "AMMORTAMENTI", "ONERI_FINANZIARI", "ATTIVO_TOTALE", "PASSIVO_TOTALE")
REC_KINDS = {
    "CE_RISULTATO": ("CE", ("RICAVI", "COSTI_VARIABILI", "COSTI_FISSI", "AMMORTAMENTI", "ONERI_FINANZIARI", "IMPOSTE", "RISULTATO_NETTO"), ("ALTRI_COMPONENTI",)),
    "SP_QUADRATURA": ("SP", ("ATTIVO_TOTALE", "PASSIVO_TOTALE", "PATRIMONIO_NETTO"), ()),
    "RF_CASSA": ("RF", ("CASSA_INIZIALE", "FLUSSO_NETTO", "CASSA_FINALE"), ()),
}
FORBIDDEN_KEYS = {
    "threshold", "soglia", "rating", "credit_rating", "giudizio_creditizio", "valutazione_creditizia", "merito_creditizio",
    "creditworthiness", "garanzia", "guarantee", "raccomandazione", "consulenza", "advice", "benchmark_universale",
    "fattibilita", "fattibilità", "bancabilita", "bancabilità", "sostenibilita", "sostenibilità", "viability",
    "feasibility", "bankability", "giudizio", "verdict", "punteggio", "score",
}
# conclusioni di merito: rifiutate in qualunque campo testuale
MERIT_PATTERNS = [re.compile(p) for p in (
    r"\bpiano (è |e' )?(sostenibile|fattibile|bancabile|realistico|credibile|solido|prudente|ottimistic\w*|garantit\w*)",
    r"\b(è|e'|non è|non e') (sostenibile|fattibile|bancabile|realistic\w*|credibile|solido|prudente|ottimistic\w*)\b",
    r"\bil piano regge\b",
)]
WHAT = "nessuna soglia, garanzia, rating, parere o conclusione di merito"
PLACEHOLDERS = {"", "n.d.", "nd", "n/a", "na", "tbd", "todo", "??", "?", "xxx", "da definire",
                "da inserire", "-", "--", "placeholder", "null", "none", "tba", "n.a.", "n/d",
                "non indicato", "non indicata", "non noto", "non nota", "non fornito", "non fornita",
                "non specificato", "non specificata", "non disponibile", "sconosciuto", "sconosciuta",
                "ignoto", "ignota", "unknown", "da confermare"}
UNKNOWN_PERIMETER = {"ignoto", "non noto", "non indicato", "sconosciuto", "unknown", "da confermare"}
CURRENCY_CODE_RE = re.compile(r"^[A-Z]{3}$")
PERIOD_RE = re.compile(r"^\d{4}(-(0[1-9]|1[0-2]))?$")
ID_RE = re.compile(r"^[A-Z]{2,5}-\d{2,}$")
FIGURE_RE = re.compile(r"\d[\d.,]*\s*(%|€|eur\b|euro\b|mila\b|milioni\b|mln\b|k\b)", re.IGNORECASE)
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


def _period(v):
    return isinstance(v, str) and bool(PERIOD_RE.match(v))


def _same(a, b):
    return abs(a - b) <= max(TOL, 1e-9 * max(abs(a), abs(b)))



def _sources_ok(rec, tag, errors):
    common.conflict_ok(rec, tag, errors)


def _source_ok(src, status, tag, errors, as_of=None, rec=None):
    """Regole comuni (scripts/common.py): VERIFICATO con documento esaminato e datato non dopo as_of; DICHIARATO con ref
    (data null ammessa con motivo); DECISIONE_APPROVATA con ref e data dell'atto di approvazione."""
    reason_ok = rec is None or _text(rec.get("reason")) or _text(rec.get("note"))
    common.source_ok(src, status, tag, errors, as_of, reason_ok)
    if status == "NON_APPLICABILE" and not (isinstance(src, dict) and _text(src.get("ref"))):
        errors.append(f"{tag}.source: NON_APPLICABILE richiede il riferimento (messaggio) in cui l'utente lo dichiara")


def _value_record(rec, tag, errors, as_of=None):
    """Controlli comuni a ipotesi e voci: stato, valore null, indicativo, fonte. Restituisce True se value è null."""
    status = rec.get("status")
    if status not in STATUSES:
        errors.append(f"{tag}.status: {status!r} fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
    v = rec.get("value")
    if v is not None and not _num(v):
        errors.append(f"{tag}.value: numero finito oppure null (il dato mancante non è 0 né un testo)")
    allowed_null = NO_DATA + ("CONFLITTO_FONTI",)
    ind = rec.get("indicative")
    if ind is not None:
        if ind != ["value"] or v is None:
            errors.append(f"{tag}.indicative: solo [\"value\"] su un valore presente (dato a voce, es. 'circa')")
        elif status not in INDICATIVE_STATUSES:
            errors.append(f"{tag}: valore indicativo registrabile solo con stato {', '.join(INDICATIVE_STATUSES)} (non {status}); non entra in nessun calcolo")
        else:
            allowed_null = allowed_null + INDICATIVE_STATUSES
    if v is None:
        if status not in allowed_null:
            errors.append(f"{tag}: valore mancante (null), stati ammessi: {', '.join(allowed_null)} (non {status}); un dato mancante non è 0")
        if not _text(rec.get("reason")):
            errors.append(f"{tag}.reason: motivo richiesto con valore mancante")
        if _text(rec.get("description")) and FIGURE_RE.search(rec["description"]):
            errors.append(f"{tag}.description: contiene una cifra ma value è null; il valore va in value/unit/source, non nel testo")
    elif status in ("MANCANTE", "NON_APPLICABILE", "CONFLITTO_FONTI"):
        errors.append(f"{tag}.value: con stato {status} il valore deve essere null")
    if status == "CONFLITTO_FONTI":
        _sources_ok(rec, tag, errors)
    else:
        _source_ok(rec.get("source"), status, tag, errors, as_of, rec)
    return v is None


def _list(doc, key, errors):
    v = doc.get(key, [])
    if not isinstance(v, list):
        errors.append(f"{key}: elenco richiesto")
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


def _usable(rec):
    return rec.get("status") in USABLE and _num(rec.get("value")) and not rec.get("indicative")


def _usable_asm(rec):
    return rec.get("status") in USABLE + ("DECISIONE_APPROVATA",) and _num(rec.get("value")) and not rec.get("indicative")


def _start(period):
    return period[:7] if isinstance(period, str) and len(period) >= 4 else None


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
    for f in ("subject", "currency"):
        if f not in ctx or (ctx.get(f) is not None and not _text(ctx.get(f))):
            errors.append(f"context.{f}: testo oppure null se l'utente non lo ha indicato (mai un segnaposto né un valore dedotto)")
    cur_raw = ctx.get("currency")
    if _text(cur_raw) and not CURRENCY_CODE_RE.match(cur_raw.strip()):
        errors.append("context.currency: codice a tre lettere maiuscole (es. EUR) oppure null")
    per = ctx.get("perimeter")
    if "perimeter" not in ctx or (per is not None and not _text(per)):
        errors.append("context.perimeter: testo oppure null se ignoto")
    for f in ("plan_start", "plan_end"):
        if f not in ctx or (ctx.get(f) is not None and not _period(ctx.get(f))):
            errors.append(f"context.{f}: periodo YYYY o YYYY-MM oppure null se non indicato (mai testo libero)")
    if _period(ctx.get("plan_start")) and _period(ctx.get("plan_end")) and _start(ctx["plan_start"]) > _start(ctx["plan_end"]):
        errors.append("context: plan_start successivo a plan_end")
    if not _iso(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta (data del messaggio dell'utente)")
    as_of = ctx.get("as_of") if _iso(ctx.get("as_of")) else None
    common.context_ok(ctx, errors, ("subject", "perimeter"))
    ctx_unknown = [f for f in ("subject", "currency", "plan_start", "plan_end") if ctx.get(f) is None]
    perimeter_unknown = per is None or (isinstance(per, str) and per.strip().lower() in UNKNOWN_PERIMETER)
    cur_ctx = cur_raw.strip().upper() if _text(cur_raw) else None

    outcome = doc.get("outcome")
    results = []
    if outcome in OUTCOMES:
        if outcome == "COMPLETO" and perimeter_unknown:
            errors.append("outcome: COMPLETO incompatibile con perimetro ignoto (context.perimeter null); usare PARZIALE o BLOCCATO_DA_DATI")
        if outcome == "COMPLETO" and ctx_unknown:
            errors.append(f"outcome: COMPLETO incompatibile con contesto incompleto (null: {', '.join(ctx_unknown)}); usare PARZIALE o BLOCCATO_DA_DATI")

    # ipotesi
    asm = _ids(_list(doc, "assumptions", errors), "assumptions", "ASM", errors)
    for a in asm.values():
        t = a["id"]
        cat = a.get("category")
        if "category" not in a or (cat is not None and cat not in ASSUMPTION_CATEGORIES):
            errors.append(f"{t}.category: una tra {', '.join(ASSUMPTION_CATEGORIES)}, oppure null se l'utente non la indica (ALTRO solo se dichiarato)")
        elif cat is None and not _text(a.get("reason")):
            errors.append(f"{t}.reason: categoria null, motivo richiesto")
        if not _text(a.get("description")):
            errors.append(f"{t}.description: richiesto (testo breve, senza cifre che stanno in value)")
        kind = a.get("kind")
        if kind not in KINDS:
            errors.append(f"{t}.kind: uno tra {', '.join(KINDS)} (un obiettivo commerciale non è una previsione certa)")
        elif a.get("status") in STATUSES and a["status"] not in KIND_STATUSES[kind]:
            errors.append(f"{t}: una voce di natura {kind} ha stato tra {', '.join(KIND_STATUSES[kind])}, non {a['status']} (un obiettivo o un'ipotesi non è un dato dichiarato né verificato)")
        if "period" not in a or (a.get("period") is not None and not _period(a.get("period"))):
            errors.append(f"{t}.period: periodo YYYY o YYYY-MM oppure null (mai testo libero)")
        elif a.get("period") is None and not _text(a.get("reason")):
            errors.append(f"{t}.reason: periodo null, motivo richiesto")
        unit = a.get("unit")
        if "unit" not in a or (unit is not None and not _text(unit)):
            errors.append(f"{t}.unit: unità di misura (testo) oppure null se non indicata")
        elif unit is None and a.get("value") is not None:
            errors.append(f"{t}.unit: un valore presente richiede la sua unità (valore, unità e fonte sono campi separati)")
        elif unit is None and not _text(a.get("reason")):
            errors.append(f"{t}.reason: unità null, motivo richiesto")
        elif _text(unit) and CURRENCY_CODE_RE.match(unit.strip()):
            if cur_ctx is None:
                errors.append(f"{t}.unit: valuta del contesto null, la valuta {unit.strip()} non si deduce; l'utente deve dichiararla (poi context.currency)")
            elif unit.strip() != cur_ctx and not _text(a.get("reason")):
                errors.append(f"{t}.reason: valuta {unit.strip()} diversa dal contesto, motivo richiesto (non omogenea)")
        _value_record(a, t, errors, as_of)

    # voci di piano
    lines = _ids(_list(doc, "lines", errors), "lines", "LIN", errors)
    keys = {}
    for ln in lines.values():
        t = ln["id"]
        st, item = ln.get("statement"), ln.get("item")
        if st not in ITEMS:
            errors.append(f"{t}.statement: uno tra {', '.join(ITEMS)}")
        elif item not in ITEMS[st]:
            errors.append(f"{t}.item: per {st} una tra {', '.join(ITEMS[st])}")
        elif _num(ln.get("value")) and item in NON_NEGATIVE and ln["value"] < 0:
            errors.append(f"{t}.value: la voce {item} non è negativa")
        if not _text(ln.get("description")):
            errors.append(f"{t}.description: richiesto")
        if "period" not in ln or (ln.get("period") is not None and not _period(ln.get("period"))):
            errors.append(f"{t}.period: periodo YYYY o YYYY-MM oppure null (mai testo libero)")
        elif ln.get("period") is None and not _text(ln.get("reason")):
            errors.append(f"{t}.reason: periodo null, motivo richiesto")
        cur = ln.get("currency")
        if "currency" not in ln or (cur is not None and not _text(cur)):
            errors.append(f"{t}.currency: valuta della voce oppure null se non indicata")
        elif (cur is None or cur.strip().upper() != (cur_ctx or "")) and not _text(ln.get("reason")):
            errors.append(f"{t}.reason: valuta diversa dal contesto o ignota, motivo richiesto (non omogenea: nessun calcolo senza cambio documentato)")
        fc = ln.get("forecast")
        if not isinstance(fc, bool):
            errors.append(f"{t}.forecast: true/false richiesto (una previsione è IPOTESI)")
        else:
            if fc and ln.get("status") != "IPOTESI" and not (ln.get("status") in NO_DATA and ln.get("value") is None):
                errors.append(f"{t}: una voce prevista (forecast true) ha stato IPOTESI, non {ln.get('status')} (salvo valore null con stato {NO_DATA_LIST})")
            if not fc and ln.get("status") == "IPOTESI":
                errors.append(f"{t}: stato IPOTESI richiede forecast true")
            if not fc and _period(ln.get("period")) and as_of and common.period_end(ln["period"]) > as_of and ln.get("carried_from") is None:
                errors.append(f"{t}.forecast: il periodo {ln['period']} non è concluso alla data di riferimento {ctx['as_of']} "
                              f"(termina il {common.period_end(ln['period'])}): è una previsione (forecast true, IPOTESI)")
        aids = ln.get("assumption_ids", [])
        if not isinstance(aids, list) or any(not isinstance(x, str) for x in aids):
            errors.append(f"{t}.assumption_ids: elenco di id ASM-nn")
            aids = []
        for x in aids:
            if x not in asm:
                errors.append(f"{t}.assumption_ids: {x} inesistente")
        vol, pri = ln.get("volume_assumption_id"), ln.get("price_assumption_id")
        if vol is not None or pri is not None:
            if ln.get("item") != "RICAVI":
                errors.append(f"{t}: volume_assumption_id e price_assumption_id solo su una voce RICAVI")
            elif vol is None or pri is None:
                errors.append(f"{t}: ricavo per volumi e prezzi richiede entrambi volume_assumption_id e price_assumption_id")
            else:
                av, ap = asm.get(vol), asm.get(pri)
                if av is None or ap is None:
                    errors.append(f"{t}: ipotesi di volume o di prezzo inesistente ({vol}, {pri})")
                else:
                    if av.get("category") != "RICAVI_VOLUMI":
                        errors.append(f"{t}.volume_assumption_id: {vol} deve avere categoria RICAVI_VOLUMI")
                    if ap.get("category") != "RICAVI_PREZZI":
                        errors.append(f"{t}.price_assumption_id: {pri} deve avere categoria RICAVI_PREZZI")
                    if ln.get("period") is not None and (av.get("period") != ln["period"] or ap.get("period") != ln["period"]):
                        errors.append(f"{t}: volume e prezzo devono riferirsi allo stesso periodo della voce ({ln['period']})")
                    for x in (vol, pri):
                        if x not in aids:
                            errors.append(f"{t}.assumption_ids: deve includere {x}")
                    if _usable_asm(av) and _usable_asm(ap):
                        results.append(t)
                        exp = product(av["value"], ap["value"])
                        if not _num(ln.get("value")) or not _same(ln["value"], exp):
                            errors.append(f"{t}.value: {ln.get('value')!r} diverso da volume x prezzo ricalcolato {exp!r} ({vol} x {pri})")
                    elif ln.get("value") is not None:
                        errors.append(f"{t}.value: volume o prezzo non utilizzabile (null, indicativo o stato non ammesso); il ricavo da volumi e prezzi deve essere null (non 0)")
        if ln.get("period") is not None and st in ITEMS and item in ITEMS.get(st, ()):
            k = (st, item, ln["period"])
            if k in keys:
                errors.append(f"{t}: voce duplicata per {st}/{item}/{ln['period']} (già {keys[k]})")
            else:
                keys[k] = t
        _value_record(ln, t, errors, as_of)

    # cassa iniziale di un anno di piano riportata dalla cassa finale storica del periodo precedente
    for ln in lines.values():
        cf = ln.get("carried_from")
        if cf is None:
            continue
        t, src = ln["id"], lines.get(cf)
        if ln.get("item") != "CASSA_INIZIALE":
            errors.append(f"{t}.carried_from: solo per CASSA_INIZIALE (riporto della CASSA_FINALE del periodo precedente)")
        elif src is None or src.get("item") != "CASSA_FINALE":
            errors.append(f"{t}.carried_from: {cf!r} deve essere una voce CASSA_FINALE esistente")
        elif not (common.period_end(src.get("period")) and common.period_end(ln.get("period"))
                  and common.period_end(src["period"]) < common.period_end(ln["period"])):
            errors.append(f"{t}.carried_from: {cf} deve riferirsi a un periodo precedente a {ln.get('period')}")
        elif src.get("forecast") is not False:
            errors.append(f"{t}.carried_from: {cf} è una previsione; il riporto senza forecast vale solo da una cassa finale storica")
        else:
            if not (_num(ln.get("value")) and _num(src.get("value")) and _same(ln["value"], src["value"])):
                errors.append(f"{t}.value: {ln.get('value')!r} diverso dalla cassa finale riportata {src.get('value')!r} ({cf})")
            if ln.get("forecast") is not False or ln.get("status") != src.get("status"):
                errors.append(f"{t}: cassa iniziale riportata da {cf}: forecast false e stesso stato ({src.get('status')})")

    # riconciliazioni (ricalcolate)
    recon = _ids(_list(doc, "reconciliations", errors), "reconciliations", "REC", errors)
    for rc in recon.values():
        t = rc["id"]
        rk = rc.get("kind")
        if rk not in REC_KINDS:
            errors.append(f"{t}.kind: uno tra {', '.join(REC_KINDS)}")
            continue
        stmt, req, opt = REC_KINDS[rk]
        if not _period(rc.get("period")):
            errors.append(f"{t}.period: periodo YYYY o YYYY-MM richiesto")
        if rc.get("status") not in STATUSES:
            errors.append(f"{t}.status: {rc.get('status')!r} fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
        for k in ("difference",):
            if rc.get(k) is not None and not _num(rc.get(k)):
                errors.append(f"{t}.{k}: numero finito oppure null")
        if rc.get("result") not in ("QUADRA", "NON_QUADRA", None):
            errors.append(f"{t}.result: QUADRA, NON_QUADRA oppure null se non calcolabile")
        lids = rc.get("line_ids")
        if not isinstance(lids, list) or any(not isinstance(x, str) for x in lids):
            errors.append(f"{t}.line_ids: elenco di id LIN-nn")
            lids = []
        by_item, problems, weakest = {}, [], 2
        for x in lids:
            ln = lines.get(x)
            if ln is None:
                errors.append(f"{t}.line_ids: {x} inesistente")
                continue
            if ln.get("statement") != stmt or ln.get("item") not in req + opt:
                errors.append(f"{t}.line_ids: {x} non fa parte di {rk} ({ln.get('statement')}/{ln.get('item')})")
                continue
            if ln["item"] in by_item:
                errors.append(f"{t}.line_ids: due voci {ln['item']}")
                continue
            by_item[ln["item"]] = ln
            why = []
            if ln.get("period") != rc.get("period"):
                why.append("periodo diverso")
            if (ln.get("currency") or "").strip().upper() != (cur_ctx or ""):
                why.append("valuta non omogenea o ignota")
            if not _usable(ln):
                why.append("valore null, indicativo o stato non ammesso")
            if why:
                problems.append(f"{x} ({', '.join(why)})")
            else:
                weakest = min(weakest, RANK[ln["status"]])
        missing = [i for i in req if i not in by_item]
        if missing or problems:
            if rc.get("result") is not None or rc.get("difference") is not None:
                errors.append(f"{t}: voci mancanti o non utilizzabili ({', '.join(missing + problems)}); result e difference devono essere null")
            if rc.get("status") not in NO_DATA or not _text(rc.get("reason")):
                errors.append(f"{t}: non calcolabile, richiesti uno stato tra {NO_DATA_LIST} e reason")
        else:
            results.append(t)
            v = {i: ln["value"] for i, ln in by_item.items()}
            if rk == "CE_RISULTATO":
                terms = [(1, v["RICAVI"])] + [(-1, v[k]) for k in ("COSTI_VARIABILI", "COSTI_FISSI", "AMMORTAMENTI",
                                                                   "ONERI_FINANZIARI", "IMPOSTE", "RISULTATO_NETTO")]
                if "ALTRI_COMPONENTI" in v:
                    terms.append((1, v["ALTRI_COMPONENTI"]))
                diff = signed_sum(terms)
            elif rk == "SP_QUADRATURA":
                diff = signed_sum([(1, v["ATTIVO_TOTALE"]), (-1, v["PASSIVO_TOTALE"]), (-1, v["PATRIMONIO_NETTO"])])
            else:
                diff = signed_sum([(1, v["CASSA_INIZIALE"]), (1, v["FLUSSO_NETTO"]), (-1, v["CASSA_FINALE"])])
            if not _num(rc.get("difference")) or not _same(rc["difference"], diff):
                errors.append(f"{t}.difference: {rc.get('difference')!r} diverso dal valore ricalcolato {diff!r}")
            exp_res = "QUADRA" if abs(diff) <= TOL else "NON_QUADRA"
            if rc.get("result") != exp_res:
                errors.append(f"{t}.result: {rc.get('result')!r}, atteso {exp_res} (differenza ricalcolata {diff!r})")
            want = RANK_NAME[weakest]
            if rc.get("status") != want:
                errors.append(f"{t}.status: {rc.get('status')!r}, atteso {want} (stato della voce più debole; una previsione rende IPOTESI)")

    gaps = _list(doc, "gaps", errors)
    _ids(gaps, "gaps", "GAP", errors)
    for g in gaps:
        if isinstance(g, dict):
            if g.get("status") not in STATUSES:
                errors.append(f"gaps.{g.get('id')}.status: fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
            if not _text(g.get("item")) or not _text(g.get("closing_data")):
                errors.append(f"gaps.{g.get('id')}: item e closing_data (il dato che chiude la lacuna) richiesti")

    if outcome == "COMPLETO":
        if not asm:
            errors.append("outcome: COMPLETO richiede almeno un'ipotesi registrata")
        if not lines:
            errors.append("outcome: COMPLETO richiede almeno una voce di piano")
        covered = {a.get("category") for a in asm.values()}
        for c in REQUIRED_CATEGORIES:
            if c not in covered:
                errors.append(f"outcome: COMPLETO richiede un'ipotesi per la categoria {c} (anche NON_APPLICABILE con riferimento)")
        if not (all(c in covered for c in REVENUE_CATEGORIES) or "RICAVI_TOTALI" in covered):
            errors.append("outcome: COMPLETO richiede le ipotesi sui ricavi: RICAVI_VOLUMI e RICAVI_PREZZI, oppure RICAVI_TOTALI")
        for a in asm.values():
            i = a["id"]
            if a.get("status") in NO_DATA and a.get("status") != "NON_APPLICABILE" or a.get("status") in ("PROPOSTA", "CONFLITTO_FONTI"):
                errors.append(f"outcome: COMPLETO incompatibile con ipotesi non confermata ({i}: {a.get('status')})")
            if a.get("indicative"):
                errors.append(f"outcome: COMPLETO incompatibile con valori indicativi ({i})")
            if a.get("status") != "NON_APPLICABILE" and (a.get("category") is None or a.get("period") is None or a.get("unit") is None):
                errors.append(f"outcome: COMPLETO incompatibile con categoria, periodo o unità non indicati ({i})")
            if a.get("status") in ("IPOTESI", "DECISIONE_APPROVATA"):
                src = a.get("source")
                if not (isinstance(src, dict) and _text(src.get("ref")) and _iso(src.get("date")) and src.get("examined") is True):
                    errors.append(f"outcome: COMPLETO richiede ipotesi documentate in una fonte esaminata e datata ({i}); "
                                  "ipotesi solo dichiarate in chat danno PARZIALE")
        for ln in lines.values():
            i = ln["id"]
            if ln.get("forecast") is True:
                if ln.get("status") != "IPOTESI":
                    errors.append(f"outcome: COMPLETO richiede previsioni IPOTESI con valore noto ({i}: {ln.get('status')})")
                src = ln.get("source")
                documented = isinstance(src, dict) and _text(src.get("ref")) and _iso(src.get("date")) and src.get("examined") is True
                if not ln.get("assumption_ids") and not documented:
                    errors.append(f"outcome: COMPLETO richiede che ogni voce prevista rimandi alle sue ipotesi o al documento "
                                  f"esaminato che la riporta (assumption_ids vuoto e fonte non esaminata in {i})")
            elif ln.get("status") != "VERIFICATO":
                errors.append(f"outcome: COMPLETO richiede voci storiche VERIFICATE con fonte esaminata, {i} è {ln.get('status')}")
            if ln.get("indicative"):
                errors.append(f"outcome: COMPLETO incompatibile con valori indicativi ({i})")
            if ln.get("period") is None:
                errors.append(f"outcome: COMPLETO incompatibile con periodo non indicato ({i})")
            if (ln.get("currency") or "").strip().upper() != (cur_ctx or ""):
                errors.append(f"outcome: COMPLETO incompatibile con valuta non omogenea o ignota ({i})")
        # per ogni periodo, la riconciliazione di ciascun prospetto (CE, SP, RF) che ha voci in quel periodo
        for p, st in sorted({(ln["period"], ln.get("statement")) for ln in lines.values() if ln.get("period")}):
            for rk, (stmt, _, _) in REC_KINDS.items():
                if stmt == st and not any(r.get("kind") == rk and r.get("period") == p and r.get("result") == "QUADRA" for r in recon.values()):
                    errors.append(f"outcome: COMPLETO richiede la riconciliazione {rk} quadrata per il periodo {p}")
        for r in recon.values():
            if r.get("result") != "QUADRA":
                errors.append(f"outcome: COMPLETO incompatibile con riconciliazione non quadrata o non calcolata ({r['id']})")
        for g in gaps:
            if isinstance(g, dict) and g.get("status") in OPEN_GAP:
                errors.append(f"outcome: COMPLETO incompatibile con lacune aperte ({g.get('id')}: {g.get('status')})")
    common.outcome_ok(doc, errors, results, common.conflict_ids(doc))
    if outcome == "COMPLETO":
        # in un piano le previsioni e le ipotesi su cui poggiano sono IPOTESI per natura: esenti, se documentate
        exempt = {a["id"] for a in asm.values() if a.get("status") in ("IPOTESI", "DECISIONE_APPROVATA")}
        exempt |= {ln["id"] for ln in lines.values() if ln.get("forecast") is True and ln.get("status") == "IPOTESI"}
        exempt |= {r["id"] for r in recon.values() if r.get("status") == "IPOTESI" and r.get("result") == "QUADRA"}
        common.complete_sweep(doc, errors, exempt)
    return errors


def main(argv):
    if len(argv) != 2:
        print("uso: validate_bizplan.py <scheda.json>", file=sys.stderr)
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
