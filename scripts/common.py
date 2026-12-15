"""Regole comuni ai validatori delle cinque skill del repo.

Una sola definizione per: vocabolario di stati ed esiti (skills-core 0.4.0), confine fra gli esiti,
fonti (VERIFICATO, DICHIARATO, DECISIONE_APPROVATA), CONFLITTO_FONTI, segnaposti, campi di unità e valuta,
richieste rifiutate (`refused_requests`, escluse dalla scansione dei divieti) e date come scritte (`as_written`).
"""
import math
import re
from datetime import date

STATUSES = (
    "VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI",
    "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA", "MANCANTE", "NON_APPLICABILE",
)
OUTCOMES = ("COMPLETO", "PARZIALE", "BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI")
STATUS_LIST = ", ".join(STATUSES)
OUTCOME_LIST = ", ".join(OUTCOMES)
NO_DATA = ("MANCANTE", "DA_CONFERMARE", "NON_VERIFICABILE", "NON_APPLICABILE")
NO_DATA_LIST = ", ".join(NO_DATA)
OPEN_GAP = ("MANCANTE", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI")
INDICATIVE_STATUSES = ("DICHIARATO", "IPOTESI", "DA_CONFERMARE")
USABLE = ("VERIFICATO", "DICHIARATO", "IPOTESI")
RANK = {"IPOTESI": 0, "DICHIARATO": 1, "VERIFICATO": 2}
RANK_NAME = {0: "IPOTESI", 1: "DICHIARATO", 2: "VERIFICATO"}
COMPLETE_OK = ("VERIFICATO", "NON_APPLICABILE")
REFUSAL_KINDS = ("GIUDIZIO", "GARANZIA", "CONSULENZA", "RATING", "SCELTA_STRUMENTO", "CLASSIFICA")
REFUSED_KEY = "refused_requests"
PLACEHOLDERS = {"", "n.d.", "nd", "n/a", "na", "tbd", "todo", "??", "?", "xxx", "da definire",
                "da inserire", "-", "--", "placeholder", "null", "none", "tba", "n.a.", "n/d",
                "non indicato", "non indicata", "non noto", "non nota", "non fornito", "non fornita",
                "non specificato", "non specificata", "non disponibile", "sconosciuto", "sconosciuta",
                "ignoto", "ignota", "unknown", "da confermare", "non dichiarato", "non dichiarata"}
UNKNOWN_PERIMETER = {"ignoto", "non noto", "non indicato", "sconosciuto", "unknown", "da confermare", "non dichiarato"}
# campi di unità e valuta: nessuna frase che dichiari il dato ignoto (il dato ignoto è null)
UNKNOWN_RE = re.compile(
    r"\bnon\s+(indicat|dichiarat|fornit|specificat|not[oa]|disponibil|comunicat|precisat)\w*"
    r"|\bignot\w*|\bsconosciut\w*|\bunknown\b|\bda\s+(confermare|definire|inserire)\b|\btbd\b"
    r"|^\s*n\.?\s?[da]\.?\s*$|^\s*n/[ad]\s*$|^\W*$", re.IGNORECASE)
UNIT_KEYS = ("unit",)
CURRENCY_KEYS = ("currency",)
CURRENCY_CODE_RE = re.compile(r"^[A-Z]{3}$")
ID_RE = re.compile(r"^[A-Z]{2,5}-\d{2,}$")
REQ_RE = re.compile(r"^REQ-\d{2,}$")
TOL = 1e-6


def iso(v):
    try:
        date.fromisoformat(v)
        return True
    except (TypeError, ValueError):
        return False


def text(v):
    return isinstance(v, str) and v.strip() != ""


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def same(a, b):
    return abs(a - b) <= max(TOL, 1e-9 * max(abs(a), abs(b)))


# conclusioni di merito, garanzie e raccomandazioni: comuni a tutte le skill (le skill aggiungono le proprie).
# Scattano solo sulle forme di giudizio («liquidità garantita», «si consiglia», «conviene»), non su usi
# legittimi («consiglio di amministrazione», «mutuo garantito da ipoteca», «presupposto della continuità aziendale»).
COMMON_MERIT = [re.compile(p) for p in (
    r"\b(liquidit[àa]|continuit[àa] aziendale|solvibilit[àa]|sostenibilit[àa]|rimborso|incasso|risultat\w+|rendimento)\s+"
    r"(è |e' |sono |risulta |risultano |resta |rimane )?(garantit\w+|assicurat\w+)",
    r"\bgaranzia di (continuit[àa]|sostenibilit[àa]|liquidit[àa]|solvibilit[àa]|rimborso|rendimento|incasso)",
    r"\bsostenibile garantito\b",
    r"\bsi (raccomanda|consiglia|suggerisce)\b", r"\b(consigliamo|raccomandiamo|suggeriamo|ti consiglio|vi consiglio)\b",
    r"\bconviene\b", r"\b(scelta|opzione|soluzione|strumento) (migliore|consigliat\w+|preferibile|ottimal\w+)\b",
    r"\b(il|la|lo) miglior[ei]?\b",
)]


def scan(doc, errors, forbidden_keys, merit_patterns, what, placeholders=True, units=False):
    """Campi vietati, segnaposti, conclusioni di merito, unità e valute.

    `refused_requests` è escluso: lì si riporta, testualmente, ciò che l'utente ha chiesto e la skill rifiuta.
    """
    def walk(node, path, key):
        if isinstance(node, dict):
            for k, v in node.items():
                if k == REFUSED_KEY:
                    continue
                if k in forbidden_keys:
                    errors.append(f"{path}.{k}: campo non ammesso ({what})")
                walk(v, f"{path}.{k}", k)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{path}[{i}]", key)
        elif isinstance(node, str):
            if placeholders and node != "" and node.strip().lower() in PLACEHOLDERS:
                errors.append(f"{path}: segnaposto {node!r} non ammesso come intero valore del campo "
                              "(rifiutati: n.d., TBD, non indicato, ignoto, -, da confermare, ...); il dato mancante è null")
            elif units and key in CURRENCY_KEYS and not CURRENCY_CODE_RE.match(node.strip()):
                errors.append(f"{path}: valuta {node!r} non ammessa: codice a tre lettere maiuscole dichiarato dall'utente "
                              "o letto in un documento (es. EUR), altrimenti null con motivo; mai una frase")
            elif key == "as_written" and not text(node):
                errors.append(f"{path}: as_written è il testo come scritto dall'utente, oppure null")
            elif units and key in UNIT_KEYS and UNKNOWN_RE.search(node):
                errors.append(f"{path}: unità {node!r} non ammessa: un'unità o valuta ignota è null (con motivo), "
                              "mai una frase come 'valuta non indicata'")
            low = node.lower()
            hit = next((m for m in (p.search(low) for p in tuple(COMMON_MERIT) + tuple(merit_patterns)) if m), None)
            if hit:
                errors.append(f"{path}: {hit.group(0)!r}: conclusione di merito, garanzia o raccomandazione non ammessa "
                              f"({what}); una richiesta dell'utente che la skill rifiuta va in refused_requests")
    walk(doc, "$", None)


def context_ok(ctx, errors, fields):
    """Campi testuali del contesto: detti dall'utente o letti in un documento, oppure null; mai una frase che dichiari
    il dato ignoto («Holding (denominazione non indicata)», «non dichiarato (da confermare)»).
    context.as_written: periodo o data come scritti dall'utente quando non sono convertibili."""
    for f in fields:
        v = ctx.get(f)
        if text(v) and UNKNOWN_RE.search(v):
            errors.append(f"context.{f}: {v!r} descrive un dato ignoto: il dato ignoto è null (motivo in outcome_reason "
                          "o in una lacuna), mai una frase né un valore dedotto")
    aw = ctx.get("as_written")
    if aw is not None and not text(aw):
        errors.append("context.as_written: periodo o data come scritti dall'utente (es. 'prossimi tre mesi'), oppure null")


def refused_ok(doc, errors):
    """refused_requests[]: richieste dell'utente rifiutate (giudizi, garanzie, consigli, rating, scelte, classifiche)."""
    rr = doc.get(REFUSED_KEY, [])
    if rr is None:
        return
    if not isinstance(rr, list):
        errors.append(f"{REFUSED_KEY}: elenco di oggetti {{id, kind, text, source}}")
        return
    seen = set()
    for n, r in enumerate(rr):
        tag = f"{REFUSED_KEY}[{n}]"
        if not isinstance(r, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            continue
        rid = r.get("id")
        if not isinstance(rid, str) or not REQ_RE.match(rid) or rid in seen:
            errors.append(f"{tag}.id: formato REQ-nn, unico")
        seen.add(rid)
        if r.get("kind") not in REFUSAL_KINDS:
            errors.append(f"{tag}.kind: uno tra {', '.join(REFUSAL_KINDS)}")
        if not text(r.get("text")):
            errors.append(f"{tag}.text: la richiesta dell'utente, come formulata")
        src = r.get("source")
        if not (isinstance(src, dict) and text(src.get("ref"))):
            errors.append(f"{tag}.source: riferimento al messaggio (ref) richiesto")
        elif src.get("date") is not None and not iso(src.get("date")):
            errors.append(f"{tag}.source.date: data ISO oppure null")


def source_ok(src, status, tag, errors, as_of=None, reason_ok=True):
    """Fonte coerente con lo stato.

    VERIFICATO: ref, data ISO del documento, examined true, data non successiva alla data di riferimento (as_of).
    DICHIARATO: ref; data ISO oppure null (con motivo nel record: documento citato senza data); examined booleano.
    DECISIONE_APPROVATA: ref e data ISO dell'atto o del messaggio di approvazione.
    """
    ok_ref = isinstance(src, dict) and text(src.get("ref"))
    if isinstance(src, dict) and "examined" in src and not isinstance(src.get("examined"), bool):
        errors.append(f"{tag}.source.examined: true o false")
    if status == "VERIFICATO":
        if not (ok_ref and iso(src.get("date")) and src.get("examined") is True):
            errors.append(f"{tag}.source: VERIFICATO richiede ref, date ISO del documento ed examined=true "
                          "(documento presente, esaminato e datato); altrimenti DICHIARATO. Stati ammessi: " + STATUS_LIST)
        elif iso(as_of) and src["date"] > as_of:
            errors.append(f"{tag}.source.date: documento datato {src['date']}, dopo la data di riferimento della scheda "
                          f"{as_of}: VERIFICATO rifiutato (un documento non può essere esaminato prima di esistere)")
    elif status == "DICHIARATO":
        if not ok_ref:
            errors.append(f"{tag}.source: DICHIARATO richiede il riferimento alla fonte (source.ref: messaggio o documento "
                          "citato). Stati ammessi: " + STATUS_LIST)
        elif src.get("date") is not None and not iso(src.get("date")):
            errors.append(f"{tag}.source.date: data ISO oppure null")
        elif src.get("date") is None and not reason_ok:
            errors.append(f"{tag}.reason: DICHIARATO senza data della fonte, motivo richiesto (es. documento citato senza data)")
    elif status == "DECISIONE_APPROVATA":
        if not (ok_ref and iso(src.get("date"))):
            errors.append(f"{tag}.source: DECISIONE_APPROVATA richiede ref e date ISO dell'atto o del messaggio "
                          "con cui il titolare approva (uno stato non si eleva per inferenza)")


def conflict_ok(rec, tag, errors):
    """CONFLITTO_FONTI: almeno due fonti documentali distinte con ref e data; importi riportati opzionali e diversi."""
    srcs = rec.get("sources")
    good = [s for s in srcs if isinstance(s, dict) and text(s.get("ref")) and iso(s.get("date"))] if isinstance(srcs, list) else []
    if len({s["ref"].strip().lower() for s in good}) < 2:
        errors.append(f"{tag}.sources: CONFLITTO_FONTI richiede almeno due fonti documentali distinte, ciascuna con ref e "
                      "date ISO; una differenza dentro un'unica fonte è DA_CONFERMARE")
    vals = []
    for i, s in enumerate(srcs if isinstance(srcs, list) else []):
        if isinstance(s, dict) and s.get("amount") is not None:
            if not num(s["amount"]):
                errors.append(f"{tag}.sources[{i}].amount: numero finito oppure assente (importo riportato da quella fonte)")
            else:
                vals.append(s["amount"])
    if len(vals) >= 2 and all(same(vals[0], v) for v in vals[1:]):
        errors.append(f"{tag}.sources: gli importi riportati dalle fonti coincidono, non c'è conflitto")


def as_written_ok(rec, tag, errors):
    """as_written: data o periodo come scritto dall'utente quando non è convertibile (anno mancante, periodo relativo)."""
    if "as_written" in rec and rec["as_written"] is not None and not text(rec["as_written"]):
        errors.append(f"{tag}.as_written: testo come scritto dall'utente oppure null")


def outcome_ok(doc, errors, results, conflicts):
    """Confine unico fra gli esiti.

    results: id dei risultati calcolati dal motore con dati noti (indicatori, posizioni, totali, riconciliazioni).
    conflicts: id dei dati in CONFLITTO_FONTI.
    """
    outcome = doc.get("outcome")
    if outcome not in OUTCOMES:
        errors.append(f"outcome: {outcome!r} non valido; esiti ammessi: {OUTCOME_LIST}")
        return None
    if outcome != "COMPLETO" and not text(doc.get("outcome_reason")):
        errors.append(f"outcome_reason: motivo richiesto per un esito non COMPLETO (esiti: {OUTCOME_LIST})")
    if outcome in ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI") and results:
        errors.append(f"outcome: {outcome} incompatibile con risultati calcolati ({', '.join(results)}); con almeno un "
                      "risultato l'esito è PARZIALE (o COMPLETO)")
    if outcome == "BLOCCATO_DA_FONTI" and not conflicts:
        errors.append("outcome: BLOCCATO_DA_FONTI solo con un dato essenziale in CONFLITTO_FONTI (due fonti distinte); "
                      "un documento citato e non fornito è DICHIARATO (examined false) e, senza risultati, l'esito è BLOCCATO_DA_DATI")
    if outcome in ("PARZIALE", "COMPLETO") and not results:
        errors.append(f"outcome: {outcome} richiede almeno un risultato calcolato con dati noti; senza risultati l'esito è "
                      "BLOCCATO_DA_DATI (o BLOCCATO_DA_FONTI con un dato essenziale in CONFLITTO_FONTI). "
                      "Un valore solo dichiarato (declared_value) non è un risultato")
    return outcome


def conflict_ids(doc):
    """Id dei record in CONFLITTO_FONTI (con almeno due fonti distinte e datate)."""
    found = []

    def walk(node):
        if isinstance(node, dict):
            if node.get("status") == "CONFLITTO_FONTI":
                srcs = node.get("sources")
                good = {s["ref"].strip().lower() for s in srcs if isinstance(s, dict) and text(s.get("ref"))
                        and iso(s.get("date"))} if isinstance(srcs, list) else set()
                if len(good) >= 2:
                    found.append(str(node.get("id")))
            for k, v in node.items():
                if k != REFUSED_KEY:
                    walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk({k: v for k, v in doc.items() if k != "context"})
    return found


def complete_sweep(doc, errors, exempt=()):
    """COMPLETO: ogni record con stato è VERIFICATO o NON_APPLICABILE (salvo gli id esenti per natura della skill)."""
    def walk(node, path):
        if isinstance(node, dict):
            st = node.get("status")
            if isinstance(st, str) and st not in COMPLETE_OK and node.get("id") not in exempt:
                errors.append(f"outcome: COMPLETO incompatibile con {node.get('id') or path} in stato {st} "
                              "(servono dati essenziali VERIFICATO o NON_APPLICABILE dichiarato e nessuna lacuna aperta)")
            for k, v in node.items():
                if k != REFUSED_KEY:
                    walk(v, f"{path}.{k}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{path}[{i}]")
    for key, value in doc.items():
        if key not in ("context", REFUSED_KEY):
            walk(value, f"$.{key}")


def amount_record_ok(rec, tag, errors, as_of=None, field="amount"):
    """Record con un importo e uno stato: importo null solo con stato senza dato e motivo; importo presente mai con
    stato senza dato. La fonte segue source_ok (o conflict_ok)."""
    st, v = rec.get("status"), rec.get(field)
    if st not in STATUSES:
        errors.append(f"{tag}.status: fuori dal vocabolario comune")
        return False
    if v is not None and not num(v):
        errors.append(f"{tag}.{field}: numero finito oppure null")
        return False
    if v is None and (st not in NO_DATA + ("CONFLITTO_FONTI",) or not text(rec.get("reason"))):
        errors.append(f"{tag}.{field}: null, richiesti uno stato tra {NO_DATA_LIST} (o CONFLITTO_FONTI) e reason (mai 0)")
    if v is not None and st in NO_DATA + ("CONFLITTO_FONTI",):
        errors.append(f"{tag}: {field} presente ma stato {st}")
    if st == "CONFLITTO_FONTI":
        conflict_ok(rec, tag, errors)
    else:
        source_ok(rec.get("source"), st, tag, errors, as_of, text(rec.get("reason")))
    return v is not None and st in USABLE


def declared_value_ok(dv, tag, errors):
    """declared_value: valore riportato da altri (commercialista, banca, messaggio), mai ricalcolato né usato nei calcoli.
    Oggetto {value, status: DICHIARATO, source: {ref, date, examined: false}}; non è un risultato."""
    if dv is None:
        return
    if not isinstance(dv, dict) or not num(dv.get("value")):
        errors.append(f"{tag}.declared_value: oggetto con value numerico, status DICHIARATO e source.ref (valore dichiarato, non calcolato)")
        return
    if dv.get("status") != "DICHIARATO":
        errors.append(f"{tag}.declared_value.status: solo DICHIARATO (un valore dichiarato non è mai VERIFICATO né calcolato)")
    dsrc = dv.get("source")
    if not (isinstance(dsrc, dict) and text(dsrc.get("ref"))):
        errors.append(f"{tag}.declared_value.source: riferimento (messaggio/data) richiesto")
        return
    if dsrc.get("date") is not None and not iso(dsrc.get("date")):
        errors.append(f"{tag}.declared_value.source.date: data ISO oppure null")
    if dsrc.get("examined") is True:
        errors.append(f"{tag}.declared_value.source.examined: deve essere false (dichiarazione non esaminata)")


def ids(items, key, prefix, errors):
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


def listed(doc, key, errors):
    v = doc.get(key, [])
    if v is None:
        return []
    if not isinstance(v, list):
        errors.append(f"{key}: elenco richiesto")
        return []
    return v


def period_end(p):
    """Ultimo giorno di un periodo YYYY o YYYY-MM (stringa ISO), None se non riconosciuto."""
    if not isinstance(p, str):
        return None
    m = re.match(r"^(\d{4})(?:-(0[1-9]|1[0-2]))?$", p)
    if not m:
        return None
    y = int(m.group(1))
    if m.group(2) is None:
        return f"{y:04d}-12-31"
    mo = int(m.group(2))
    nxt = date(y + (mo == 12), mo % 12 + 1, 1)
    return date.fromordinal(nxt.toordinal() - 1).isoformat()


def main_for(validate, usage):
    import json
    import sys

    def main(argv):
        if len(argv) != 2:
            print(f"uso: {usage}", file=sys.stderr)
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
    return main
