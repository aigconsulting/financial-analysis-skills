#!/usr/bin/env python3
"""Valida una scheda di revisione delle prestazioni (vedi financial-performance-reviewer/references/performance-template.md).

La scheda NON esprime giudizi sulla bontà dei risultati: riporta indicatori calcolati o dichiarati con fonte,
confronti aritmetici ed evidenze mancanti. Controlla forma, ricalcolabilità e tracciabilità.
Regole: dato mancante = null (mai 0 né segnaposto; il rifiuto vale solo per l'intero valore del campo);
un indicatore CALCOLATO (ROE, ROA, current ratio, DSO, DIO, DPO) è ricalcolato con scripts/indicators.py da due input
referenziati (voci giuste per il tipo, stesso periodo, valuta del contesto, valore noto non indicativo); denominatore non positivo
= non calcolabile (null); un indicatore DICHIARATO sta in declared_value con fonte (VERIFICATO solo se la fonte è esaminata e datata);
il confronto (periodo precedente, scenario contro base, benchmark documentato e omogeneo) riporta solo differenza e verso ricalcolati,
con lo stato del lato più debole; previsioni e scenari sono IPOTESI; CONFLITTO_FONTI solo con due fonti documentali distinte e valore null;
COMPLETO solo con contesto noto e tutto VERIFICATO; nessuna soglia, rating, punteggio, parere o conclusione di merito.
"""
import json
import math
import re
import sys
from datetime import date

try:
    from scripts.indicators import ratio, days
except ImportError:  # esecuzione diretta
    import os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from indicators import ratio, days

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
INPUT_ITEMS = ("RICAVI", "UTILE_NETTO", "PATRIMONIO_NETTO_MEDIO", "RISULTATO_OPERATIVO", "ATTIVO_MEDIO", "ATTIVO_CORRENTE",
               "PASSIVO_CORRENTE", "CREDITI_COMMERCIALI_MEDI", "RICAVI_A_CREDITO", "SCORTE_MEDIE", "COSTO_VENDUTO",
               "DEBITI_COMMERCIALI_MEDI", "ACQUISTI_A_CREDITO", "ALTRO")
# kind: (item numeratore, item denominatore, tipo, unità)
KINDS = {
    "ROE": ("UTILE_NETTO", "PATRIMONIO_NETTO_MEDIO", "ratio", "rapporto"),
    "ROA": ("RISULTATO_OPERATIVO", "ATTIVO_MEDIO", "ratio", "rapporto"),
    "CURRENT_RATIO": ("ATTIVO_CORRENTE", "PASSIVO_CORRENTE", "ratio", "rapporto"),
    "DSO": ("CREDITI_COMMERCIALI_MEDI", "RICAVI_A_CREDITO", "days", "giorni"),
    "DIO": ("SCORTE_MEDIE", "COSTO_VENDUTO", "days", "giorni"),
    "DPO": ("DEBITI_COMMERCIALI_MEDI", "ACQUISTI_A_CREDITO", "days", "giorni"),
}
AGAINST = ("PERIODO_PRECEDENTE", "SCENARIO_BASE", "BENCHMARK")
FORBIDDEN_KEYS = {
    "threshold", "soglia", "rating", "credit_rating", "giudizio_creditizio", "valutazione_creditizia", "merito_creditizio",
    "creditworthiness", "garanzia", "guarantee", "raccomandazione", "consulenza", "advice", "benchmark_universale",
    "giudizio", "verdict", "valutazione", "assessment", "punteggio", "score", "severity", "gravita", "gravità",
    "rilevanza", "relevance", "continuita", "continuità", "going_concern",
}
_ADJ = r"(buon\w+|ottim\w+|eccellent\w+|scars\w+|pessim\w+|soddisfacent\w+|insoddisfacent\w+|deludent\w+|solid\w+|debol\w+|positiv\w+|negativ\w+|adeguat\w+|inadeguat\w+|critic\w+|preoccupant\w+|brillant\w+)"
_NOUN = r"(performance|redditivit\w+|liquidit\w+|situazione|andamento|gestione)"
MERIT_PATTERNS = [re.compile(p) for p in (
    rf"\b{_ADJ}\s+{_NOUN}\b", rf"\b{_NOUN}\s+(è |risulta |appare |sembra )?{_ADJ}\b",
    r"\b(è|risulta|appare|sembra|sono|risultano) (migliorat\w+|peggiorat\w+|in miglioramento|in peggioramento|sana|sano|sane|sani|virtuos\w+|a rischio)\b",
    r"\bin (miglioramento|peggioramento|salute)\b", r"\b(sopra|sotto|al di sopra|al di sotto) (della |dei |del |la )?(media|benchmark|soglia|settore)\b",
    r"\bin linea con (le attese|il budget|il benchmark|il settore)\b", r"\bcriticit\w+",
    r"\bvalutazione (positiva|negativa|complessiva)\b", r"\bgarantit[oaie]\b", r"\bgaranzia di (continuità|sostenibilità|liquidità|solvibilità)",
    r"\bcontinuità aziendale\b", r"\bsi (raccomanda|consiglia)\b", r"\b(consigliamo|raccomandiamo)\b", r"\bconviene\b",
    r"\b(è|e'|non è|non e') sostenibile\b",
)]
PLACEHOLDERS = {"", "n.d.", "nd", "n/a", "na", "tbd", "todo", "??", "?", "xxx", "da definire",
                "da inserire", "-", "--", "placeholder", "null", "none", "tba", "n.a.", "n/d",
                "non indicato", "non indicata", "non noto", "non nota", "non fornito", "non fornita",
                "non specificato", "non specificata", "non disponibile", "sconosciuto", "sconosciuta",
                "ignoto", "ignota", "unknown", "da confermare"}
UNKNOWN_PERIMETER = {"ignoto", "non noto", "non indicato", "sconosciuto", "unknown", "da confermare"}
CURRENCY_CODE_RE = re.compile(r"^[A-Z]{3}$")
PERIOD_RE = re.compile(r"^\d{4}(-(0[1-9]|1[0-2]))?$")
ID_RE = re.compile(r"^[A-Z]{2,5}-\d{2,}$")
FIGURE_RE = re.compile(r"\d[\d.,]*\s*(%|€|eur\b|euro\b|mila\b|milioni\b|mln\b|k\b|giorni\b)", re.IGNORECASE)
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


def _walk(node, path, errors):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in FORBIDDEN_KEYS:
                errors.append(f"{path}.{k}: campo non ammesso (nessuna soglia, rating, punteggio, giudizio, garanzia o consulenza)")
            _walk(v, f"{path}.{k}", errors)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk(v, f"{path}[{i}]", errors)
    elif isinstance(node, str):
        if node != "" and node.strip().lower() in PLACEHOLDERS:
            errors.append(f"{path}: segnaposto {node!r} non ammesso come intero valore del campo (rifiutati: n.d., TBD, non indicato, ignoto, -, da confermare, ...); il dato mancante è null. Le frasi descrittive restano ammesse")
        low = node.lower()
        if any(p.search(low) for p in MERIT_PATTERNS):
            errors.append(f"{path}: conclusione di merito, garanzia o raccomandazione non ammessa (la scheda riporta indicatori, confronti aritmetici ed evidenze mancanti, non giudizi)")


def _conflict_sources(rec, tag, errors):
    srcs = rec.get("sources")
    good = [s for s in srcs if isinstance(s, dict) and _text(s.get("ref")) and _iso(s.get("date"))] if isinstance(srcs, list) else []
    if len({s["ref"].strip().lower() for s in good}) < 2:
        errors.append(f"{tag}.sources: CONFLITTO_FONTI richiede almeno due fonti documentali distinte, ciascuna con ref e date ISO")


def _source_ok(src, status, tag, errors):
    ok_ref = isinstance(src, dict) and _text(src.get("ref"))
    if status == "VERIFICATO":
        if not (ok_ref and _iso(src.get("date")) and src.get("examined") is True):
            errors.append(f"{tag}.source: VERIFICATO richiede ref, date ISO ed examined=true (fonte esaminata e datata); "
                          "altrimenti usare DICHIARATO. Stati ammessi: " + STATUS_LIST)
    elif status == "DICHIARATO":
        if not ok_ref:
            errors.append(f"{tag}.source: DICHIARATO richiede il riferimento alla fonte (source.ref, messaggio e data). Stati ammessi: " + STATUS_LIST)
        elif src.get("date") is not None and not _iso(src.get("date")):
            errors.append(f"{tag}.source.date: data ISO oppure null")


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


def _ival(ind):
    """Valore numerico di un indicatore (calcolato o dichiarato), oppure None."""
    if ind.get("origin") == "DICHIARATO":
        dv = ind.get("declared_value")
        return dv.get("value") if isinstance(dv, dict) and _num(dv.get("value")) else None
    return ind.get("value") if _num(ind.get("value")) else None


def _iusable(ind):
    return ind.get("status") in USABLE and _ival(ind) is not None


def validate(doc):
    errors = []
    if not isinstance(doc, dict):
        return ["radice: deve essere un oggetto"]
    _walk(doc, "$", errors)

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
    if "period" not in ctx or (ctx.get("period") is not None and not _period(ctx.get("period"))):
        errors.append("context.period: periodo YYYY o YYYY-MM oppure null se non indicato (mai testo libero)")
    per = ctx.get("perimeter")
    if "perimeter" not in ctx or (per is not None and not _text(per)):
        errors.append("context.perimeter: testo oppure null se ignoto")
    if not _iso(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta")
    ctx_unknown = [f for f in ("subject", "currency", "period") if ctx.get(f) is None]
    perimeter_unknown = per is None or (isinstance(per, str) and per.strip().lower() in UNKNOWN_PERIMETER)
    cur_ctx = cur_raw.strip().upper() if _text(cur_raw) else None
    as_of_m = ctx["as_of"][:7] if _iso(ctx.get("as_of")) else None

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

    # input
    inputs = _ids(_list(doc, "inputs", errors), "inputs", "INP", errors)
    for i in inputs.values():
        t = i["id"]
        status = i.get("status")
        if i.get("item") not in INPUT_ITEMS:
            errors.append(f"{t}.item: uno tra {', '.join(INPUT_ITEMS)}")
        if not _text(i.get("description")):
            errors.append(f"{t}.description: richiesto")
        if "period" not in i or (i.get("period") is not None and not _period(i.get("period"))):
            errors.append(f"{t}.period: periodo YYYY o YYYY-MM oppure null (mai testo libero)")
        elif i.get("period") is None and not _text(i.get("reason")):
            errors.append(f"{t}.reason: periodo null, motivo richiesto")
        cur = i.get("currency")
        if "currency" not in i or (cur is not None and not _text(cur)):
            errors.append(f"{t}.currency: valuta oppure null se non indicata")
        elif (cur is None or cur.strip().upper() != (cur_ctx or "")) and not _text(i.get("reason")):
            errors.append(f"{t}.reason: valuta diversa dal contesto o ignota, motivo richiesto (non omogenea: nessun calcolo senza cambio documentato)")
        if status not in STATUSES:
            errors.append(f"{t}.status: {status!r} fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
        v = i.get("value")
        if v is not None and not _num(v):
            errors.append(f"{t}.value: numero finito oppure null (il dato mancante non è 0 né un testo)")
        allowed_null = NO_DATA + ("CONFLITTO_FONTI",)
        ind = i.get("indicative")
        if ind is not None:
            if ind != ["value"] or v is None:
                errors.append(f"{t}.indicative: solo [\"value\"] su un valore presente (dato a voce, es. 'circa')")
            elif status not in INDICATIVE_STATUSES:
                errors.append(f"{t}: valore indicativo registrabile solo con stato {', '.join(INDICATIVE_STATUSES)} (non {status}); non entra in nessun calcolo")
            else:
                allowed_null = allowed_null + INDICATIVE_STATUSES
        if v is None:
            if status not in allowed_null:
                errors.append(f"{t}: valore mancante (null), stati ammessi: {', '.join(allowed_null)} (non {status}); un dato mancante non è 0")
            if not _text(i.get("reason")):
                errors.append(f"{t}.reason: motivo richiesto con valore mancante")
            if _text(i.get("description")) and FIGURE_RE.search(i["description"]):
                errors.append(f"{t}.description: contiene una cifra ma value è null; il valore va in value, non nel testo")
        elif status in ("MANCANTE", "NON_APPLICABILE", "CONFLITTO_FONTI"):
            errors.append(f"{t}.value: con stato {status} il valore deve essere null")
        if status == "CONFLITTO_FONTI":
            _conflict_sources(i, t, errors)
        else:
            _source_ok(i.get("source"), status, t, errors)
        fc, sc = i.get("forecast"), i.get("scenario")
        if not isinstance(fc, bool):
            errors.append(f"{t}.forecast: true/false richiesto (una previsione è IPOTESI)")
        else:
            if fc and status != "IPOTESI" and not (status in NO_DATA and v is None):
                errors.append(f"{t}: un dato previsto (forecast true) ha stato IPOTESI, non {status} (salvo valore null con stato {NO_DATA_LIST})")
            if not fc and status == "IPOTESI":
                errors.append(f"{t}: stato IPOTESI richiede forecast true")
            if not fc and _period(i.get("period")) and as_of_m and i["period"][:7] > as_of_m:
                errors.append(f"{t}.forecast: il periodo {i['period']} è successivo alla data di riferimento {ctx['as_of']}; è una previsione (forecast true, IPOTESI)")
        if sc is not None:
            if not _text(sc):
                errors.append(f"{t}.scenario: etichetta di testo oppure assente/null (base)")
            elif not (fc is True and (status == "IPOTESI" or v is None)):
                errors.append(f"{t}: un dato di scenario ha forecast true e stato IPOTESI (parametri forniti dall'utente)")

    # indicatori
    inds = _ids(_list(doc, "indicators", errors), "indicators", "IND", errors)
    for ind in inds.values():
        t = ind["id"]
        kind, origin, status = ind.get("kind"), ind.get("origin"), ind.get("status")
        if kind not in KINDS:
            errors.append(f"{t}.kind: uno tra {', '.join(KINDS)}")
            continue
        num_item, den_item, mode, unit = KINDS[kind]
        if ind.get("unit") != unit:
            errors.append(f"{t}.unit: per {kind} l'unità è {unit!r}")
        if "period" not in ind or (ind.get("period") is not None and not _period(ind.get("period"))):
            errors.append(f"{t}.period: periodo YYYY o YYYY-MM oppure null (mai testo libero)")
        elif ind.get("period") is None and not _text(ind.get("reason")):
            errors.append(f"{t}.reason: periodo null, motivo richiesto")
        if status not in STATUSES:
            errors.append(f"{t}.status: {status!r} fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
        sc = ind.get("scenario")
        if sc is not None and not _text(sc):
            errors.append(f"{t}.scenario: etichetta di testo oppure assente/null (base)")
            sc = None
        fc = ind.get("forecast")
        if not isinstance(fc, bool):
            errors.append(f"{t}.forecast: true/false richiesto")
            fc = False
        if origin == "DICHIARATO":
            dv = ind.get("declared_value")
            if ind.get("value") is not None or ind.get("numerator_id") is not None or ind.get("denominator_id") is not None:
                errors.append(f"{t}: un indicatore DICHIARATO non è calcolato: value, numerator_id e denominator_id sono null; il valore sta in declared_value")
            if not isinstance(dv, dict) or not _num(dv.get("value")):
                errors.append(f"{t}.declared_value: oggetto con value numerico e source (valore riportato, non ricalcolato)")
                continue
            if status not in USABLE:
                errors.append(f"{t}.status: un indicatore dichiarato ha stato VERIFICATO (fonte esaminata e datata), DICHIARATO (riferimento) o IPOTESI (previsione)")
            if status == "IPOTESI" and not (fc or sc is not None):
                errors.append(f"{t}: stato IPOTESI richiede forecast true o uno scenario")
            if (fc or sc is not None) and status != "IPOTESI":
                errors.append(f"{t}: un indicatore previsto o di scenario ha stato IPOTESI, non {status}")
            if status == "VERIFICATO" or status == "DICHIARATO":
                _source_ok(dv.get("source"), status, f"{t}.declared_value", errors)
            elif status == "IPOTESI" and not (isinstance(dv.get("source"), dict) and _text(dv["source"].get("ref"))):
                errors.append(f"{t}.declared_value.source: riferimento (messaggio/data) richiesto")
        elif origin == "CALCOLATO":
            if ind.get("declared_value") is not None:
                errors.append(f"{t}.declared_value: solo per indicatori DICHIARATO")
            pd = ind.get("period_days")
            if mode == "days":
                if pd is not None and (type(pd) is not int or pd <= 0):
                    errors.append(f"{t}.period_days: intero positivo oppure null (giorni del periodo, non dedotti)")
                    pd = None
            elif pd is not None:
                errors.append(f"{t}.period_days: solo per DSO, DIO e DPO")
            if ind.get("value") is not None and not _num(ind.get("value")):
                errors.append(f"{t}.value: numero finito oppure null (il dato mancante non è 0 né un testo)")
            ids = (ind.get("numerator_id"), ind.get("denominator_id"))
            ins, bad = [], []
            for role, x, want in (("numerator_id", ids[0], num_item), ("denominator_id", ids[1], den_item)):
                src = inputs.get(x)
                if src is None:
                    errors.append(f"{t}.{role}: {x!r} inesistente (serve un input {want})")
                    bad.append(role)
                    continue
                if src.get("item") != want:
                    errors.append(f"{t}.{role}: {x} è {src.get('item')}, per {kind} serve {want}")
                    bad.append(role)
                    continue
                ins.append(src)
                if src.get("scenario") not in (None, sc):
                    errors.append(f"{t}.{role}: {x} appartiene allo scenario {src.get('scenario')!r}; un indicatore usa input base o del proprio scenario")
                    bad.append(role)
                if src.get("period") != ind.get("period"):
                    errors.append(f"{t}.{role}: periodo di {x} diverso da quello dell'indicatore (nessun confronto o rapporto fra periodi diversi)")
                    bad.append(role)
            if bad or len(ins) < 2:
                continue
            reasons = []
            for src in ins:
                if (src.get("currency") or "").strip().upper() != (cur_ctx or ""):
                    reasons.append(f"{src['id']} in valuta non omogenea o ignota")
                if not _usable(src):
                    reasons.append(f"{src['id']} con valore null, indicativo o stato non ammesso")
            if mode == "days" and pd is None:
                reasons.append("period_days non indicato")
            expected = None
            if not reasons:
                try:
                    expected = (ratio(ins[0]["value"], ins[1]["value"]) if mode == "ratio"
                                else days(ins[0]["value"], ins[1]["value"], pd))
                except ValueError:
                    expected = None
                if expected is None:
                    reasons.append("denominatore non positivo o saldo negativo")
            if expected is None:
                if ind.get("value") is not None:
                    errors.append(f"{t}.value: indicatore non calcolabile ({'; '.join(reasons)}); il valore deve essere null (non 0)")
                if status not in ("MANCANTE", "NON_APPLICABILE") or not _text(ind.get("reason")):
                    errors.append(f"{t}: non calcolabile, richiesti stato MANCANTE o NON_APPLICABILE e reason")
            else:
                if not _num(ind.get("value")) or not _same(ind["value"], expected):
                    errors.append(f"{t}.value: {ind.get('value')!r} diverso dal valore ricalcolato {expected!r}")
                weakest = min(RANK[s["status"]] for s in ins)
                if sc is not None or fc or any(s.get("forecast") for s in ins):
                    weakest = 0
                    if not fc:
                        errors.append(f"{t}.forecast: true richiesto quando un input è previsto o di scenario")
                want = RANK_NAME[weakest]
                if status != want:
                    errors.append(f"{t}.status: {status!r}, atteso {want} (lo stato è quello dell'input più debole; una previsione o uno scenario lo rende IPOTESI)")
        else:
            errors.append(f"{t}.origin: CALCOLATO oppure DICHIARATO")

    # confronti
    cmps = _ids(_list(doc, "comparisons", errors), "comparisons", "CMP", errors)
    for c in cmps.values():
        t = c["id"]
        cur = inds.get(c.get("indicator_id"))
        against = c.get("against")
        if cur is None:
            errors.append(f"{t}.indicator_id: {c.get('indicator_id')!r} inesistente")
            continue
        if against not in AGAINST:
            errors.append(f"{t}.against: uno tra {', '.join(AGAINST)}")
            continue
        if c.get("status") not in STATUSES:
            errors.append(f"{t}.status: {c.get('status')!r} fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
        for k in ("delta",):
            if c.get(k) is not None and not _num(c.get(k)):
                errors.append(f"{t}.{k}: numero finito oppure null")
        if c.get("direction") not in ("SUPERIORE", "INFERIORE", "UGUALE", None):
            errors.append(f"{t}.direction: SUPERIORE, INFERIORE, UGUALE oppure null (verso aritmetico, non un giudizio)")
        ref_val, ref_rank, homogeneous_ok, structural = None, None, True, True
        if against == "BENCHMARK":
            b = c.get("benchmark")
            if c.get("reference_indicator_id") is not None:
                errors.append(f"{t}.reference_indicator_id: null per un confronto con benchmark")
            if not isinstance(b, dict):
                errors.append(f"{t}.benchmark: oggetto {{kind, value, homogeneous, source}} richiesto")
                continue
            if b.get("kind") != cur.get("kind"):
                errors.append(f"{t}.benchmark.kind: {b.get('kind')!r} diverso dal tipo di indicatore {cur.get('kind')!r} (confronto non omogeneo)")
                structural = False
            if b.get("value") is not None and not _num(b.get("value")):
                errors.append(f"{t}.benchmark.value: numero finito oppure null")
            if b.get("homogeneous") not in (True, False, None):
                errors.append(f"{t}.benchmark.homogeneous: true, false o null (stesso indicatore, periodo, perimetro e definizione)")
            bs = b.get("source")
            if not (isinstance(bs, dict) and _text(bs.get("ref")) and _iso(bs.get("date"))):
                errors.append(f"{t}.benchmark.source: un benchmark richiede un documento citato con ref e date ISO (nessun benchmark inventato o universale)")
                structural = False
            elif not isinstance(bs.get("examined"), bool):
                errors.append(f"{t}.benchmark.source.examined: true/false richiesto")
                structural = False
            else:
                ref_rank = 2 if bs["examined"] else 1
            ref_val = b.get("value") if _num(b.get("value")) else None
            homogeneous_ok = b.get("homogeneous") is True
        else:
            if c.get("benchmark") is not None:
                errors.append(f"{t}.benchmark: null per un confronto con un altro indicatore")
            ref = inds.get(c.get("reference_indicator_id"))
            if ref is None:
                errors.append(f"{t}.reference_indicator_id: {c.get('reference_indicator_id')!r} inesistente")
                continue
            if ref.get("kind") != cur.get("kind"):
                errors.append(f"{t}: i due indicatori hanno tipo diverso ({cur.get('kind')} / {ref.get('kind')}); si confrontano solo indicatori omogenei")
                structural = False
            if against == "PERIODO_PRECEDENTE":
                pc, pr = cur.get("period"), ref.get("period")
                if not (_period(pc) and _period(pr) and len(pc) == len(pr) and pr < pc):
                    errors.append(f"{t}: il periodo di riferimento ({pr!r}) deve precedere {pc!r} ed avere la stessa forma (anno con anno, mese con mese)")
                    structural = False
                if cur.get("scenario") != ref.get("scenario"):
                    errors.append(f"{t}: periodo precedente solo fra indicatori dello stesso scenario")
                    structural = False
            else:
                if cur.get("scenario") is None or ref.get("scenario") is not None:
                    errors.append(f"{t}: SCENARIO_BASE confronta un indicatore di scenario con il corrispondente di base")
                    structural = False
                if cur.get("period") != ref.get("period"):
                    errors.append(f"{t}: scenario e base devono riferirsi allo stesso periodo")
                    structural = False
            if _iusable(ref):
                ref_val, ref_rank = _ival(ref), RANK[ref["status"]]
        cur_val = _ival(cur) if _iusable(cur) else None
        if cur_val is not None and cur.get("status") in RANK:
            cur_rank = RANK[cur["status"]]
        else:
            cur_val, cur_rank = None, None
        if not structural:
            continue
        if cur_val is not None and ref_val is not None and homogeneous_ok and ref_rank is not None:
            delta = cur_val - ref_val
            direction = "UGUALE" if abs(delta) <= TOL else ("SUPERIORE" if delta > 0 else "INFERIORE")
            if not _num(c.get("delta")) or not _same(c["delta"], delta):
                errors.append(f"{t}.delta: {c.get('delta')!r} diverso dal valore ricalcolato {delta!r} (indicatore meno riferimento)")
            if c.get("direction") != direction:
                errors.append(f"{t}.direction: {c.get('direction')!r}, atteso {direction}")
            want = RANK_NAME[min(cur_rank, ref_rank)]
            if c.get("status") != want:
                errors.append(f"{t}.status: {c.get('status')!r}, atteso {want} (stato del lato più debole)")
        else:
            if c.get("delta") is not None or c.get("direction") is not None:
                errors.append(f"{t}: confronto non calcolabile (valore mancante o benchmark non omogeneo); delta e direction devono essere null")
            if c.get("status") not in NO_DATA or not _text(c.get("reason")):
                errors.append(f"{t}: non calcolabile, richiesti uno stato tra {NO_DATA_LIST} e reason")

    # riconciliazioni (non ricalcolate) e lacune di evidenza
    recon = _ids(_list(doc, "reconciliations", errors), "reconciliations", "REC", errors)
    for rid, rc in recon.items():
        if not _text(rc.get("check")):
            errors.append(f"{rid}.check: richiesto")
        if rc.get("status") not in STATUSES:
            errors.append(f"{rid}.status: {rc.get('status')!r} fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
        if rc.get("status") == "CONFLITTO_FONTI":
            _conflict_sources(rc, rid, errors)
        else:
            _source_ok(rc.get("source"), rc.get("status"), rid, errors)
    allids = set(inputs) | set(inds) | set(cmps) | set(recon)
    gaps = _list(doc, "evidence_gaps", errors)
    _ids(gaps, "evidence_gaps", "EVD", errors)
    for g in gaps:
        if isinstance(g, dict):
            if g.get("status") not in STATUSES:
                errors.append(f"evidence_gaps.{g.get('id')}.status: fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
            if not _text(g.get("item")) or not _text(g.get("closing_data")):
                errors.append(f"evidence_gaps.{g.get('id')}: item e closing_data (il dato che chiude la lacuna) richiesti")
            refs = g.get("refs", [])
            if not isinstance(refs, list) or any(x not in allids for x in refs):
                errors.append(f"evidence_gaps.{g.get('id')}.refs: elenco di id esistenti (INP, IND, CMP, REC)")

    if outcome == "COMPLETO":
        if not inds:
            errors.append("outcome: COMPLETO richiede almeno un indicatore")
        for i in inputs.values():
            if i.get("status") != "VERIFICATO":
                errors.append(f"outcome: COMPLETO richiede input VERIFICATI con fonte esaminata, {i['id']} è {i.get('status')}")
            if i.get("indicative"):
                errors.append(f"outcome: COMPLETO incompatibile con valori indicativi ({i['id']})")
            if i.get("forecast") is True or i.get("scenario") is not None:
                errors.append(f"outcome: COMPLETO incompatibile con previsioni o scenari ({i['id']})")
            if (i.get("currency") or "").strip().upper() != (cur_ctx or ""):
                errors.append(f"outcome: COMPLETO incompatibile con valuta non omogenea o ignota ({i['id']})")
            if i.get("period") is None:
                errors.append(f"outcome: COMPLETO incompatibile con periodo non indicato ({i['id']})")
        for x in inds.values():
            if x.get("status") != "VERIFICATO" or _ival(x) is None:
                errors.append(f"outcome: COMPLETO richiede indicatori calcolati o riportati da fonte esaminata, con valore noto e VERIFICATI ({x['id']}: {x.get('status')})")
            if x.get("scenario") is not None or x.get("forecast") is True:
                errors.append(f"outcome: COMPLETO incompatibile con previsioni o scenari ({x['id']})")
            if x.get("period") is None:
                errors.append(f"outcome: COMPLETO incompatibile con periodo non indicato ({x['id']})")
        for c in cmps.values():
            if c.get("delta") is None or c.get("status") != "VERIFICATO":
                errors.append(f"outcome: COMPLETO richiede confronti calcolati e VERIFICATI ({c['id']}: {c.get('status')})")
        for g in gaps:
            if isinstance(g, dict) and g.get("status") in OPEN_GAP:
                errors.append(f"outcome: COMPLETO incompatibile con lacune di evidenza aperte ({g.get('id')}: {g.get('status')})")
        for rc in recon.values():
            if rc.get("status") in OPEN_GAP:
                errors.append(f"outcome: COMPLETO incompatibile con riconciliazione non confermata ({rc['id']}: {rc.get('status')})")
    if outcome in ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"):
        for x in inds.values():
            if _ival(x) is not None:
                errors.append(f"outcome: {outcome} incompatibile con l'indicatore {x['id']} calcolato o dichiarato; con almeno un indicatore l'esito è PARZIALE (il dato o la fonte mancante resta tra le lacune)")
    return errors


def main(argv):
    if len(argv) != 2:
        print("uso: validate_performance.py <scheda.json>", file=sys.stderr)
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
