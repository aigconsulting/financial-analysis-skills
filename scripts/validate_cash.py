#!/usr/bin/env python3
"""Valida una scheda di gestione della liquidità (vedi financial-cash-management/references/cash-template.md).

Controlla forma, ricalcolabilità e tracciabilità; non valuta la bontà dell'analisi.
Regole: dato mancante = null (mai 0 né segnaposto); la posizione netta di periodo
(saldo iniziale + incassi - pagamenti) è ricalcolata solo con dati noti, nella stessa valuta e nello stesso periodo,
da flussi e saldi referenziati; importi indicativi, valute o periodi diversi non entrano nel calcolo;
una previsione è IPOTESI e rende IPOTESI ogni posizione che la usa; VERIFICATO solo con fonte esaminata e datata;
DICHIARATO con riferimento; CONFLITTO_FONTI solo con due fonti documentali distinte e valore null;
COMPLETO solo con contesto e orizzonte noti, saldi e flussi VERIFICATI nella valuta del contesto, nessuna lacuna aperta;
nessuna soglia, garanzia di liquidità, rating o parere finanziario/legale.
Scadenza: due_date (giorno ISO) può essere null se il flusso è assegnato a un periodo dichiarato (nessun giorno inventato);
due_period (YYYY-MM) opzionale registra la scadenza a livello di mese. Saldo con data successiva a as_of solo come previsione
(forecast true, IPOTESI o DA_CONFERMARE). Scenari alternativi: campo scenario (assente o null = base).
"""
import json
import math
import re
import sys
from datetime import date

try:
    from scripts.indicators import total, net_position
    from scripts import common
except ImportError:  # esecuzione diretta
    import os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from indicators import total, net_position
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
INDICATIVE_STATUSES = ("DICHIARATO", "IPOTESI", "DA_CONFERMARE")
USABLE = ("VERIFICATO", "DICHIARATO", "IPOTESI")  # stati di un dato usabile in un calcolo
RANK = {"IPOTESI": 0, "DICHIARATO": 1, "VERIFICATO": 2}
OPEN_GAP = ("MANCANTE", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI")
DIRECTIONS = ("incasso", "pagamento")
CATEGORIES = ("CLIENTI", "FORNITORI", "FISCALE", "PERSONALE", "DEBITO", "INVESTIMENTI", "ALTRO")
CATEGORIES_LIST = ", ".join(CATEGORIES)
FORBIDDEN_KEYS = {
    "threshold", "soglia", "rating", "credit_rating", "giudizio_creditizio", "valutazione_creditizia",
    "merito_creditizio", "creditworthiness", "liquidita_garantita", "liquidità_garantita",
    "garanzia", "guarantee", "raccomandazione", "consulenza", "advice", "benchmark_universale",
}
# forme di giudizio sulla liquidità (oltre a common.COMMON_MERIT)
MERIT_PATTERNS = [re.compile(p) for p in (
    r"\bliquidit[àa] (è |e' |risulta )?(sufficient\w+|insufficient\w+|adeguat\w+|a rischio|tranquill\w+)",
    r"\b(serve|servirà|occorre|chiedete|chiedere|richiedete) (un |il )?(fido|finanziamento)\b",
)]
WHAT = "nessuna soglia, garanzia di liquidità, rating, giudizio o consulenza"
PLACEHOLDERS = {"", "n.d.", "nd", "n/a", "na", "tbd", "todo", "??", "?", "xxx", "da definire",
                "da inserire", "-", "--", "placeholder", "null", "none", "tba", "n.a.", "n/d",
                "non indicato", "non indicata", "non noto", "non nota", "non fornito", "non fornita",
                "non specificato", "non specificata", "non disponibile", "sconosciuto", "sconosciuta",
                "ignoto", "ignota", "unknown", "da confermare"}
UNKNOWN_PERIMETER = {"ignoto", "non noto", "non indicato", "sconosciuto", "unknown", "da confermare"}
CURRENCY_CODE_RE = re.compile(r"^[A-Z]{3}$")
PERIOD_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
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


def _same(a, b):
    return abs(a - b) <= max(TOL, 1e-9 * max(abs(a), abs(b)))



def _source_amounts(srcs, tag, errors):
    """Importo riportato da ciascuna fonte in conflitto (opzionale, mai usato nei calcoli)."""
    if not isinstance(srcs, list):
        return
    vals = []
    for i, s in enumerate(srcs):
        if isinstance(s, dict) and s.get("amount") is not None:
            if not _num(s["amount"]):
                errors.append(f"{tag}.sources[{i}].amount: numero finito oppure assente (importo riportato da quella fonte)")
            else:
                vals.append(s["amount"])
    if len(vals) >= 2 and all(_same(vals[0], v) for v in vals[1:]):
        errors.append(f"{tag}.sources: gli importi riportati dalle fonti coincidono, non c'è conflitto")


def _source_ok(src, status, tag, errors, as_of=None, rec=None):
    """Regole comuni (scripts/common.py): VERIFICATO con documento esaminato e datato non dopo as_of; DICHIARATO con ref
    (data null ammessa con motivo); DECISIONE_APPROVATA con ref e data dell'atto di approvazione."""
    reason_ok = rec is None or _text(rec.get("reason")) or _text(rec.get("note"))
    common.source_ok(src, status, tag, errors, as_of, reason_ok)


def _record(rec, tag, nullable, errors, optional=(), as_of=None):
    """Controlli comuni a saldi e flussi. Restituisce True se ci sono null."""
    status = rec.get("status")
    if status not in STATUSES:
        errors.append(f"{tag}.status: {status!r} fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
    for k in tuple(nullable) + tuple(optional):
        v = rec.get(k)
        if k in ("due_date", "balance_date"):
            if v is not None and not _iso(v):
                errors.append(f"{tag}.{k}: data ISO oppure null")
        elif v is not None and not _num(v):
            errors.append(f"{tag}.{k}: numero finito oppure null (il dato mancante non è 0 né un testo)")
    if "amount" in nullable and _num(rec.get("amount")) and rec["amount"] < 0 and tag.startswith("FLW"):
        errors.append(f"{tag}.amount: importo di un flusso non negativo (il segno è dato da direction)")
    has_null = any(rec.get(k) is None for k in nullable)
    allowed_null = NO_DATA + ("CONFLITTO_FONTI",)
    ind = rec.get("indicative")
    if ind is not None:
        if ind != ["amount"] or rec.get("amount") is None:
            errors.append(f"{tag}.indicative: solo [\"amount\"] su un importo valorizzato (dato a voce, es. 'circa')")
        elif status not in INDICATIVE_STATUSES:
            errors.append(f"{tag}: importo indicativo registrabile solo con stato {', '.join(INDICATIVE_STATUSES)} (non {status}); non entra in nessun calcolo")
        else:
            allowed_null = allowed_null + INDICATIVE_STATUSES
    if has_null:
        if status not in allowed_null:
            errors.append(f"{tag}: dati mancanti (null), stati ammessi: {NO_DATA_LIST} (non {status}); un campo mancante non è 0")
        if not _text(rec.get("reason")):
            errors.append(f"{tag}.reason: motivo richiesto con dati mancanti")
    if status == "CONFLITTO_FONTI":
        if any(rec.get(k) is not None for k in nullable if k != "balance_date" and k != "due_date"):
            errors.append(f"{tag}: CONFLITTO_FONTI richiede importo null (nessuna fonte prevale)")
        srcs = rec.get("sources")
        good = [s for s in srcs if isinstance(s, dict) and _text(s.get("ref")) and _iso(s.get("date"))] if isinstance(srcs, list) else []
        if len({s["ref"].strip().lower() for s in good}) < 2:
            errors.append(f"{tag}.sources: CONFLITTO_FONTI richiede almeno due fonti documentali distinte, ciascuna con ref e date ISO")
        _source_amounts(srcs, tag, errors)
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


def _usable(rec):
    return (rec.get("status") in USABLE and _num(rec.get("amount")) and not rec.get("indicative"))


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
    cur_ctx_raw = ctx.get("currency")
    if _text(cur_ctx_raw) and not CURRENCY_CODE_RE.match(cur_ctx_raw.strip()):
        errors.append("context.currency: codice a tre lettere maiuscole (es. EUR) oppure null")
    per = ctx.get("perimeter")
    if "perimeter" not in ctx or (per is not None and not _text(per)):
        errors.append("context.perimeter: testo oppure null se ignoto")
    hz = ctx.get("horizon")
    if not isinstance(hz, dict) or set(hz) != {"start", "end"} or any(hz[k] is not None and not _iso(hz[k]) for k in hz):
        errors.append("context.horizon: oggetto {start, end}, ciascuno data ISO oppure null se l'orizzonte non è indicato")
        hz = {"start": None, "end": None}
    elif hz["start"] and hz["end"] and hz["start"] > hz["end"]:
        errors.append("context.horizon: start successivo a end")
    if not _iso(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta (data del messaggio dell'utente)")
    as_of = ctx.get("as_of") if _iso(ctx.get("as_of")) else None
    common.context_ok(ctx, errors, ("subject", "period", "perimeter"))
    ctx_unknown = [f for f in ("subject", "currency", "period") if ctx.get(f) is None]
    ctx_unknown += [f"horizon.{k}" for k in ("start", "end") if hz.get(k) is None]
    perimeter_unknown = per is None or (isinstance(per, str) and per.strip().lower() in UNKNOWN_PERIMETER)
    cur_ctx = cur_ctx_raw.strip().upper() if _text(cur_ctx_raw) else None

    outcome = doc.get("outcome")
    if outcome in OUTCOMES:
        if outcome == "COMPLETO" and perimeter_unknown:
            errors.append("outcome: COMPLETO incompatibile con perimetro ignoto (context.perimeter null); usare PARZIALE o BLOCCATO_DA_DATI")
        if outcome == "COMPLETO" and ctx_unknown:
            errors.append(f"outcome: COMPLETO incompatibile con contesto incompleto (null: {', '.join(ctx_unknown)}); usare PARZIALE o BLOCCATO_DA_DATI")

    # saldi di cassa
    bals = _list(doc, "balances", errors)
    bal = _ids(bals, "balances", "CAS", errors)
    for b in bal.values():
        t = b["id"]
        if "account" not in b or (b.get("account") is not None and not _text(b.get("account"))):
            errors.append(f"{t}.account: conto o cassa oppure null se non indicato (mai un segnaposto)")
        elif b.get("account") is None and not _text(b.get("reason")):
            errors.append(f"{t}.reason: conto null, motivo richiesto")
        if b.get("perimeter") is not None and not _text(b.get("perimeter")):
            errors.append(f"{t}.perimeter: perimetro del singolo saldo come dichiarato (es. società, conto di gruppo) oppure null")
        cur = b.get("currency")
        if "currency" not in b or (cur is not None and not _text(cur)):
            errors.append(f"{t}.currency: valuta del saldo oppure null se non indicata")
        elif cur is None or cur.strip().upper() != (cur_ctx or ""):
            if not _text(b.get("reason")):
                errors.append(f"{t}.reason: valuta diversa dal contesto o ignota, motivo richiesto (non omogenea: nessuna somma senza cambio documentato)")
        bd = b.get("balance_date")
        bfc = b.get("forecast")
        if bfc is not None and not isinstance(bfc, bool):
            errors.append(f"{t}.forecast: true/false oppure assente")
            bfc = None
        future = _iso(bd) and _iso(ctx.get("as_of")) and bd > ctx["as_of"]
        if bfc is True:
            if not future:
                errors.append(f"{t}.forecast: un saldo previsto ha balance_date successiva alla data di riferimento {ctx.get('as_of')}")
            if b.get("status") not in ("IPOTESI", "DA_CONFERMARE"):
                errors.append(f"{t}: un saldo previsto (forecast true) ha stato IPOTESI o DA_CONFERMARE, non {b.get('status')}")
            if not _text(b.get("reason")):
                errors.append(f"{t}.reason: saldo previsto, motivo richiesto (previsione, non saldo)")
        elif future:
            errors.append(f"{t}.balance_date: un saldo non può essere successivo alla data di riferimento; una cassa futura si registra come previsione (forecast true, stato IPOTESI o DA_CONFERMARE)")
        # saldo senza data: registrabile (anche DICHIARATO, con motivo), ma non entra in nessun calcolo
        if b.get("balance_date") is None and not _text(b.get("reason")):
            errors.append(f"{t}.reason: saldo senza data (balance_date null), motivo richiesto; non entra nei calcoli")
        _record(b, t, ("amount",), errors, optional=("balance_date",), as_of=as_of)

    # incassi e pagamenti attesi
    flows = _list(doc, "flows", errors)
    flw = _ids(flows, "flows", "FLW", errors)
    for f in flw.values():
        t = f["id"]
        if f.get("direction") is None and f.get("status") == "NON_APPLICABILE":
            pass  # categoria dichiarata assente («nessun affitto»): direzione non necessaria, il flusso non entra in nessuna posizione
        elif f.get("direction") not in DIRECTIONS:
            errors.append(f"{t}.direction: uno tra {', '.join(DIRECTIONS)} (null solo per un flusso NON_APPLICABILE: categoria dichiarata assente)")
        if "category" not in f or (f.get("category") is not None and f.get("category") not in CATEGORIES):
            errors.append(f"{t}.category: una tra {CATEGORIES_LIST}, oppure null se l'utente non la indica (ALTRO solo se dichiarato)")
        elif f.get("category") is None and not _text(f.get("reason")):
            errors.append(f"{t}.reason: categoria null, motivo richiesto")
        if not _text(f.get("description")):
            errors.append(f"{t}.description: richiesto")
        if "period" not in f or (f.get("period") is not None and not _text(f.get("period"))):
            errors.append(f"{t}.period: periodo (etichetta) oppure null se non indicato")
        elif f.get("period") is None and not _text(f.get("reason")):
            errors.append(f"{t}.reason: periodo null, motivo richiesto")
        cur = f.get("currency")
        if "currency" not in f or (cur is not None and not _text(cur)):
            errors.append(f"{t}.currency: valuta del flusso oppure null se non indicata")
        elif cur is None or cur.strip().upper() != (cur_ctx or ""):
            if not _text(f.get("reason")):
                errors.append(f"{t}.reason: valuta diversa dal contesto o ignota, motivo richiesto")
        if not isinstance(f.get("forecast"), bool):
            errors.append(f"{t}.forecast: true/false richiesto (una previsione è IPOTESI)")
        elif f["forecast"] and f.get("status") != "IPOTESI" and not (f.get("status") in NO_DATA and f.get("amount") is None):
            errors.append(f"{t}: un flusso previsto (forecast true) ha stato IPOTESI, non {f.get('status')} (salvo importo null con stato {NO_DATA_LIST})")
        sc = f.get("scenario")
        if sc is not None:
            if not _text(sc):
                errors.append(f"{t}.scenario: etichetta di testo oppure assente/null (base)")
            elif not (f.get("forecast") is True and (f.get("status") == "IPOTESI" or f.get("amount") is None)):
                errors.append(f"{t}: un flusso di scenario ha forecast true e stato IPOTESI (parametri forniti dall'utente)")
        dp = f.get("due_period")
        if dp is not None:
            if not (isinstance(dp, str) and PERIOD_RE.match(dp)):
                errors.append(f"{t}.due_period: mese YYYY-MM oppure null")
            else:
                if _iso(f.get("due_date")) and f["due_date"][:7] != dp:
                    errors.append(f"{t}.due_period: {dp} non coincide con il mese di due_date {f['due_date']}")
                if hz.get("start") and hz.get("end") and not (hz["start"][:7] <= dp <= hz["end"][:7]):
                    errors.append(f"{t}.due_period: {dp} fuori dall'orizzonte {hz['start']} / {hz['end']}")
        dd = f.get("due_date")
        if _iso(dd) and hz.get("start") and hz.get("end") and not (hz["start"] <= dd <= hz["end"]):
            errors.append(f"{t}.due_date: fuori dall'orizzonte {hz['start']} / {hz['end']}")
        # movimento avvenuto: VERIFICATO solo con prova del movimento (estratto esaminato), mai per un flusso futuro
        st_ = f.get("settled")
        if st_ is not None and not isinstance(st_, bool):
            errors.append(f"{t}.settled: true/false oppure assente")
            st_ = None
        src_ = f.get("source") if isinstance(f.get("source"), dict) else {}
        if st_ is True:
            if f.get("forecast") is not False:
                errors.append(f"{t}: un movimento avvenuto (settled true) non è una previsione: forecast false")
            if not (_iso(dd) and as_of and dd <= as_of):
                errors.append(f"{t}.due_date: un movimento avvenuto (settled true) ha la data del movimento, non successiva alla data di riferimento {as_of}")
            elif f.get("status") == "VERIFICATO" and _iso(src_.get("date")) and dd > src_["date"]:
                errors.append(f"{t}: movimento del {dd} successivo alla data del documento che lo prova ({src_['date']})")
        if f.get("status") == "VERIFICATO" and st_ is not True:
            errors.append(f"{t}: un flusso VERIFICATO richiede settled true (movimento già avvenuto e provato da un documento esaminato, "
                          "es. estratto conto); un incasso o pagamento futuro rispetto alla data di riferimento è IPOTESI o DICHIARATO")
        # scadenza: due_date null ammesso se il flusso è assegnato a un periodo dichiarato (nessun giorno inventato)
        if f.get("period") is None:
            _record(f, t, ("amount", "due_date"), errors, as_of=as_of)
        else:
            _record(f, t, ("amount",), errors, optional=("due_date",), as_of=as_of)

    # posizione netta per periodo
    poss = _list(doc, "positions", errors)
    pos = _ids(poss, "positions", "POS", errors)
    for p in pos.values():
        t = p["id"]
        if not _text(p.get("period")):
            errors.append(f"{t}.period: periodo richiesto")
        if p.get("currency") is not None and not _text(p.get("currency")):
            errors.append(f"{t}.currency: valuta oppure null")
        status, closing = p.get("status"), p.get("closing")
        psc = p.get("scenario")
        if psc is not None and not _text(psc):
            errors.append(f"{t}.scenario: etichetta di testo oppure assente/null (base)")
            psc = None
        if status not in STATUSES:
            errors.append(f"{t}.status: {status!r} fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
        for k in ("opening", "inflows", "outflows", "closing"):
            if p.get(k) is not None and not _num(p.get(k)):
                errors.append(f"{t}.{k}: numero finito oppure null (il dato mancante non è 0)")
        fids = p.get("flow_ids")
        if not isinstance(fids, list) or any(not isinstance(x, str) for x in fids):
            errors.append(f"{t}.flow_ids: elenco di id FLW-nn")
            fids = []
        inputs_ok = True
        weakest = 2
        problems = []
        # saldo iniziale: da un saldo o dalla posizione precedente
        ob, op = p.get("opening_balance_id"), p.get("opening_position_id")
        if p.get("opening") is not None:
            if (ob is None) == (op is None):
                errors.append(f"{t}: saldo iniziale valorizzato richiede esattamente uno tra opening_balance_id e opening_position_id")
                inputs_ok = False
            elif ob is not None:
                src = bal.get(ob)
                if src is None:
                    errors.append(f"{t}.opening_balance_id: {ob} inesistente")
                    inputs_ok = False
                elif not _usable(src):
                    errors.append(f"{t}: saldo {ob} non utilizzabile (importo null, indicativo o stato non ammesso); la posizione non si calcola, opening null")
                    inputs_ok = False
                elif src.get("balance_date") is None:
                    errors.append(f"{t}: saldo {ob} senza data (balance_date null): non apre una posizione, opening null")
                    inputs_ok = False
                elif (src.get("currency") or "").strip().upper() != (cur_ctx or ""):
                    errors.append(f"{t}: saldo {ob} in valuta non omogenea o ignota; opening null")
                    inputs_ok = False
                elif not _same(src["amount"], p["opening"]):
                    errors.append(f"{t}.opening: {p['opening']!r} diverso dal saldo {ob} ({src['amount']!r})")
                else:
                    weakest = min(weakest, RANK[src["status"]])
            else:
                src = pos.get(op)
                if src is None or op == t:
                    errors.append(f"{t}.opening_position_id: {op} inesistente o la posizione stessa")
                    inputs_ok = False
                elif src.get("scenario") not in (None, psc):
                    errors.append(f"{t}.opening_position_id: {op} appartiene a un altro scenario ({src.get('scenario')!r}); una posizione apre da base o dal proprio scenario")
                    inputs_ok = False
                elif not _num(src.get("closing")):
                    errors.append(f"{t}: posizione {op} senza saldo finale; opening null")
                    inputs_ok = False
                elif not _same(src["closing"], p["opening"]):
                    errors.append(f"{t}.opening: {p['opening']!r} diverso dal saldo finale di {op} ({src['closing']!r})")
                else:
                    weakest = min(weakest, RANK.get(src.get("status"), 0))
        # flussi del periodo
        groups = {"incasso": [], "pagamento": []}
        bad_group = {"incasso": False, "pagamento": False}
        for fid in fids:
            fl = flw.get(fid)
            if fl is None:
                errors.append(f"{t}.flow_ids: {fid} inesistente")
                continue
            d = fl.get("direction")
            if d not in groups:
                continue
            groups[d].append(fl)
            reasons = []
            if fl.get("scenario") not in (None, psc):
                errors.append(f"{t}.flow_ids: {fid} appartiene allo scenario {fl.get('scenario')!r}, la posizione è {'dello scenario ' + repr(psc) if psc else 'base'}")
            if fl.get("period") != p.get("period"):
                reasons.append("periodo diverso")
            if (fl.get("currency") or "").strip().upper() != (cur_ctx or ""):
                reasons.append("valuta non omogenea o ignota")
            if not _usable(fl):
                reasons.append("importo null, indicativo o stato non ammesso")
            if reasons:
                bad_group[d] = True
                problems.append(f"{fid} ({', '.join(reasons)})")
            else:
                weakest = min(weakest, RANK[fl["status"]])
        for d, field in (("incasso", "inflows"), ("pagamento", "outflows")):
            v = p.get(field)
            if bad_group[d]:
                if v is not None:
                    errors.append(f"{t}.{field}: flussi non utilizzabili nel calcolo ({'; '.join(problems)}); {field} deve essere null")
            elif not groups[d]:
                if v is not None:
                    errors.append(f"{t}.{field}: nessun flusso di tipo {d} referenziato, {field} deve essere null (nessuno zero dedotto: dichiarare un flusso con importo 0)")
            elif v is None:
                pass
            else:
                exp = total(x["amount"] for x in groups[d])
                if not _same(v, exp):
                    errors.append(f"{t}.{field}: {v!r} diverso dalla somma dei flussi referenziati {exp!r}")
        if p.get("opening") is None or p.get("inflows") is None or p.get("outflows") is None:
            if closing is not None:
                errors.append(f"{t}.closing: input mancanti, il saldo finale deve essere null (non 0)")
            partial = [k for k in ("opening", "inflows", "outflows") if p.get(k) is not None]
            if partial:
                errors.append(f"{t}: posizione non calcolata (closing null): anche {', '.join(partial)} devono essere null "
                              "(nessun parziale in una posizione incompleta; i dati restano nei saldi e nei flussi)")
            if status not in NO_DATA or not _text(p.get("reason")):
                errors.append(f"{t}: input mancanti, richiesti uno stato tra {NO_DATA_LIST} e reason")
        elif not inputs_ok:
            pass
        else:
            if cur_ctx is None or (p.get("currency") or "").strip().upper() != cur_ctx:
                errors.append(f"{t}.currency: la posizione netta si calcola solo nella valuta del contesto dichiarata dall'utente (closing null altrimenti)")
            exp = net_position(p["opening"], p["inflows"], p["outflows"])
            if closing is None or not _same(closing, exp):
                errors.append(f"{t}.closing: {closing!r} diverso dal valore ricalcolato {exp!r} (saldo iniziale + incassi - pagamenti)")
            if psc is not None:
                weakest = 0  # uno scenario è sempre un'ipotesi
            want = {0: "IPOTESI", 1: "DICHIARATO", 2: "VERIFICATO"}[weakest]
            if status != want:
                errors.append(f"{t}.status: {status!r}, atteso {want} (lo stato della posizione è quello del suo input più debole; una previsione o uno scenario la rende IPOTESI)")
        if status == "VERIFICATO" and closing is None:
            errors.append(f"{t}: VERIFICATO richiede un saldo finale calcolato")

    pk = doc.get("peak_need")
    if pk is not None:
        if not isinstance(pk, dict):
            errors.append("peak_need: oggetto {value, status, reason} oppure assente")
        else:
            base = [p for p in pos.values() if p.get("scenario") is None]  # il picco riguarda solo lo scenario base
            closes = [p.get("closing") for p in base]
            curs = {(p.get("currency") or "").strip().upper() for p in base}
            computable = bool(closes) and all(_num(c) for c in closes) and curs == {cur_ctx}
            if computable:
                exp = max(0.0, -min(closes))
                if not _num(pk.get("value")) or not _same(pk["value"], exp):
                    errors.append(f"peak_need.value: {pk.get('value')!r} diverso dal valore ricalcolato {exp!r} (massimo tra 0 e l'opposto del saldo finale minimo)")
                if pk.get("status") not in USABLE:
                    errors.append(f"peak_need.status: uno tra {', '.join(USABLE)}")
                else:
                    w = min(RANK[p["status"]] for p in base if p.get("status") in RANK)
                    want = {0: "IPOTESI", 1: "DICHIARATO", 2: "VERIFICATO"}[w]
                    if pk["status"] != want:
                        errors.append(f"peak_need.status: {pk['status']!r}, atteso {want} (stato della posizione più debole)")
            else:
                if pk.get("value") is not None:
                    errors.append("peak_need.value: posizioni non tutte calcolate o non omogenee, il valore deve essere null")
                if pk.get("status") not in NO_DATA or not _text(pk.get("reason")):
                    errors.append(f"peak_need: non calcolabile, richiesti uno stato tra {NO_DATA_LIST} e reason")

    recs = _list(doc, "reconciliations", errors)
    recon = _ids(recs, "reconciliations", "REC", errors)
    for rid, rc in recon.items():
        if not _text(rc.get("check")):
            errors.append(f"{rid}.check: richiesto")
        if rc.get("status") not in STATUSES:
            errors.append(f"{rid}.status: {rc.get('status')!r} fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
        if rc.get("status") == "CONFLITTO_FONTI":
            srcs = rc.get("sources")
            good = [s for s in srcs if isinstance(s, dict) and _text(s.get("ref")) and _iso(s.get("date"))] if isinstance(srcs, list) else []
            if len({s["ref"].strip().lower() for s in good}) < 2:
                errors.append(f"{rid}.sources: CONFLITTO_FONTI richiede almeno due fonti documentali distinte, ciascuna con ref e date ISO")
            _source_amounts(srcs, rid, errors)
        else:
            _source_ok(rc.get("source"), rc.get("status"), rid, errors, as_of, rc)

    gaps = _list(doc, "gaps", errors)
    _ids(gaps, "gaps", "GAP", errors)
    for g in gaps:
        if isinstance(g, dict):
            if g.get("status") not in STATUSES:
                errors.append(f"gaps.{g.get('id')}.status: fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
            if not _text(g.get("item")) or not _text(g.get("closing_data")):
                errors.append(f"gaps.{g.get('id')}: item e closing_data (il dato che chiude la lacuna) richiesti")

    if outcome == "COMPLETO":
        if not bal:
            errors.append("outcome: COMPLETO richiede almeno un saldo di cassa registrato")
        if not flw:
            errors.append("outcome: COMPLETO richiede almeno un flusso registrato")
        if not pos:
            errors.append("outcome: COMPLETO richiede almeno una posizione netta calcolata")
        for r in list(bal.values()) + list(flw.values()):
            i = r["id"]
            if r["id"] in flw and r.get("status") == "NON_APPLICABILE":
                continue  # categoria dichiarata assente, con riferimento
            if r.get("status") != "VERIFICATO":
                errors.append(f"outcome: COMPLETO richiede dati VERIFICATI con fonte esaminata, {i} è {r.get('status')} (una previsione è IPOTESI)")
            if r.get("indicative"):
                errors.append(f"outcome: COMPLETO incompatibile con importi indicativi ({i})")
            if (r.get("currency") or "").strip().upper() != (cur_ctx or ""):
                errors.append(f"outcome: COMPLETO incompatibile con valuta non omogenea o ignota ({i})")
        for b in bal.values():
            if b.get("account") is None:
                errors.append(f"outcome: COMPLETO incompatibile con conto non indicato ({b['id']})")
        for f in flw.values():
            if f.get("status") == "NON_APPLICABILE":
                continue
            if f.get("period") is None:
                errors.append(f"outcome: COMPLETO incompatibile con periodo non indicato ({f['id']})")
            if f.get("due_date") is None:
                errors.append(f"outcome: COMPLETO incompatibile con scadenza (due_date) non indicata ({f['id']})")
            if f.get("category") is None:
                errors.append(f"outcome: COMPLETO incompatibile con categoria non indicata ({f['id']})")
            if f.get("scenario") is not None:
                errors.append(f"outcome: COMPLETO incompatibile con flussi di scenario ({f['id']})")
        for b in bal.values():
            if b.get("forecast") is True:
                errors.append(f"outcome: COMPLETO incompatibile con saldi previsti ({b['id']})")
        for p in pos.values():
            if p.get("closing") is None or p.get("status") != "VERIFICATO":
                errors.append(f"outcome: COMPLETO richiede posizioni calcolate e VERIFICATE ({p['id']}: {p.get('status')})")
        for g in gaps:
            if isinstance(g, dict) and g.get("status") in OPEN_GAP:
                errors.append(f"outcome: COMPLETO incompatibile con lacune aperte ({g.get('id')}: {g.get('status')})")
        for rc in recon.values():
            if rc.get("status") in OPEN_GAP:
                errors.append(f"outcome: COMPLETO incompatibile con riconciliazione non confermata ({rc['id']}: {rc.get('status')})")
    results = [p["id"] for p in pos.values() if _num(p.get("closing"))]
    common.outcome_ok(doc, errors, results, common.conflict_ids(doc))
    if outcome == "COMPLETO":
        common.complete_sweep(doc, errors)
    if cur_ctx is None:
        for p in pos.values():
            if p.get("closing") is not None:
                errors.append(f"{p['id']}: valuta del contesto null, nessuna posizione si calcola in una valuta non dichiarata dall'utente")
    return errors


def main(argv):
    if len(argv) != 2:
        print("uso: validate_cash.py <scheda.json>", file=sys.stderr)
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
