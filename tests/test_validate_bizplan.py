import copy
import json
import pathlib
import subprocess
import sys
import unittest

from scripts.validate_bizplan import validate, STATUSES, OUTCOMES

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "financial-business-plan-designer" / "references" / "example-bizplan.json"
DOC = {"ref": "Bilancio 2025 demo (dato sintetico)", "date": "2026-01-03", "examined": True}
MSG = {"ref": "Messaggio utente demo del 2026-01-04 (dato sintetico)", "date": "2026-01-04", "examined": False}
BUDGET = {"ref": "Budget 2026 demo approvato (dato sintetico)", "date": "2026-01-03", "examined": True}


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def by(doc, key, iid):
    return next(i for i in doc[key] if i["id"] == iid)


def asm(i, cat, value, unit, kind="ipotesi", status="IPOTESI", period="2026", src=None):
    return {"id": f"ASM-{i:02d}", "category": cat, "description": f"Ipotesi {cat}", "kind": kind, "period": period,
            "value": value, "unit": unit, "status": status, "reason": None if value is not None else "Non applicabile, dichiarato dall'utente",
            "source": dict(src or MSG)}


def line(i, st, item, period, value, forecast, status, aids=(), src=None, **extra):
    d = {"id": f"LIN-{i:02d}", "statement": st, "item": item, "description": f"Voce {item}", "period": period, "currency": "EUR",
         "value": value, "forecast": forecast, "status": status, "reason": None, "assumption_ids": list(aids),
         "source": dict(src) if src else None}
    d.update(extra)
    return d


def complete():
    """Piano COMPLETO: 2025 storico VERIFICATO, 2026 previsione IPOTESI, tutte le riconciliazioni quadrate."""
    cats = [("RICAVI_VOLUMI", 1000, "unità"), ("RICAVI_PREZZI", 150, "EUR per unità"), ("COSTI_VARIABILI", 60000, "EUR"),
            ("COSTI_FISSI", 40000, "EUR"), ("CAPEX", 20000, "EUR"), ("AMMORTAMENTI", 10000, "EUR"),
            ("CAPITALE_CIRCOLANTE", 60, "giorni"), ("IMPOSTE", 11000, "EUR")]
    assumptions = [asm(i + 1, c, v, u, src=BUDGET) for i, (c, v, u) in enumerate(cats)]
    assumptions.append(asm(9, "FINANZIAMENTI", None, None, kind="dato", status="NON_APPLICABILE", period=None))
    ce = [("RICAVI", 150000, ["ASM-01", "ASM-02"]), ("COSTI_VARIABILI", 60000, ["ASM-03"]), ("COSTI_FISSI", 40000, ["ASM-04"]),
          ("AMMORTAMENTI", 10000, ["ASM-06"]), ("ONERI_FINANZIARI", 3000, ["ASM-09"]), ("IMPOSTE", 11000, ["ASM-08"]),
          ("RISULTATO_NETTO", 26000, ["ASM-01"])]
    lines = []
    for n, (item, v, a) in enumerate(ce, 1):
        extra = {"volume_assumption_id": "ASM-01", "price_assumption_id": "ASM-02"} if item == "RICAVI" else {}
        lines.append(line(n, "CE", item, "2026", v, True, "IPOTESI", a, **extra))
    lines += [line(8, "SP", "ATTIVO_TOTALE", "2025", 500000, False, "VERIFICATO", src=DOC),
              line(9, "SP", "PASSIVO_TOTALE", "2025", 320000, False, "VERIFICATO", src=DOC),
              line(10, "SP", "PATRIMONIO_NETTO", "2025", 180000, False, "VERIFICATO", src=DOC),
              line(11, "RF", "CASSA_INIZIALE", "2025", 30000, False, "VERIFICATO", src=DOC),
              line(12, "RF", "FLUSSO_NETTO", "2025", 5000, False, "VERIFICATO", src=DOC),
              line(13, "RF", "CASSA_FINALE", "2025", 35000, False, "VERIFICATO", src=DOC)]
    # le tre voci di RF 2025 sono storiche; il CE 2026 è previsione
    recs = [{"id": "REC-01", "kind": "CE_RISULTATO", "period": "2026", "line_ids": [f"LIN-{i:02d}" for i in range(1, 8)],
             "difference": 0, "result": "QUADRA", "status": "IPOTESI", "reason": None},
            {"id": "REC-02", "kind": "SP_QUADRATURA", "period": "2025", "line_ids": ["LIN-08", "LIN-09", "LIN-10"],
             "difference": 0, "result": "QUADRA", "status": "VERIFICATO", "reason": None},
            {"id": "REC-03", "kind": "RF_CASSA", "period": "2025", "line_ids": ["LIN-11", "LIN-12", "LIN-13"],
             "difference": 0, "result": "QUADRA", "status": "VERIFICATO", "reason": None}]
    # servono anche SP e RF per il 2026 (ogni periodo con voci richiede le tre riconciliazioni)
    n = 14
    for item, v in (("ATTIVO_TOTALE", 540000), ("PASSIVO_TOTALE", 334000), ("PATRIMONIO_NETTO", 206000)):
        lines.append(line(n, "SP", item, "2026", v, True, "IPOTESI", ["ASM-01"])); n += 1
    for item, v in (("CASSA_INIZIALE", 35000), ("FLUSSO_NETTO", 16000), ("CASSA_FINALE", 51000)):
        lines.append(line(n, "RF", item, "2026", v, True, "IPOTESI", ["ASM-05"])); n += 1
    # CE 2025 storico
    ce25 = [("RICAVI", 140000), ("COSTI_VARIABILI", 56000), ("COSTI_FISSI", 38000), ("AMMORTAMENTI", 9000),
            ("ONERI_FINANZIARI", 3000), ("IMPOSTE", 10000), ("RISULTATO_NETTO", 24000)]
    first = n
    for item, v in ce25:
        lines.append(line(n, "CE", item, "2025", v, False, "VERIFICATO", src=DOC)); n += 1
    recs += [
        {"id": "REC-04", "kind": "SP_QUADRATURA", "period": "2026", "line_ids": ["LIN-14", "LIN-15", "LIN-16"],
         "difference": 540000 - 334000 - 206000, "result": "QUADRA", "status": "IPOTESI", "reason": None},
        {"id": "REC-05", "kind": "RF_CASSA", "period": "2026", "line_ids": ["LIN-17", "LIN-18", "LIN-19"],
         "difference": 0, "result": "QUADRA", "status": "IPOTESI", "reason": None},
        {"id": "REC-06", "kind": "CE_RISULTATO", "period": "2025", "line_ids": [f"LIN-{i:02d}" for i in range(first, first + 7)],
         "difference": 0, "result": "QUADRA", "status": "VERIFICATO", "reason": None}]
    return {"context": {"subject": "Azienda demo SRL", "currency": "EUR", "perimeter": "individuale",
                        "plan_start": "2025", "plan_end": "2026", "as_of": "2026-01-05"},
            "outcome": "COMPLETO", "outcome_reason": None,
            "assumptions": assumptions, "lines": lines, "reconciliations": recs, "gaps": []}


class ValidateBizplan(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_vocabulary(self):
        self.assertEqual(len(STATUSES), 10)
        self.assertEqual(len(OUTCOMES), 4)

    def test_example_passes(self):
        self.assertEqual(validate(sample()), [])

    def test_complete_fixture_passes(self):
        self.assertEqual(validate(complete()), [])

    def test_cli_on_example(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_bizplan.py"), str(EXAMPLE)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("PASS", r.stdout)

    def test_cli_fails_on_bad_file(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_bizplan.py"), str(ROOT / "nonesiste.json")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)

    # vocabolario ed esiti
    def test_status_outside_vocabulary(self):
        a = sample(); by(a, "assumptions", "ASM-01")["status"] = "CONFERMATO"
        self.bad(a, "fuori dal vocabolario")

    def test_outcome_outside_vocabulary(self):
        a = sample(); a["outcome"] = "FALLITO"
        self.bad(a, "non valido; esiti ammessi")

    def test_outcome_needs_reason(self):
        a = sample(); a["outcome_reason"] = None
        self.bad(a, "outcome_reason")
        a["outcome_reason"] = "Dati parziali"
        self.assertEqual(validate(a), [])

    # null-friendly e segnaposti
    def test_placeholder_rejected_only_as_whole_value(self):
        for ph in ("n.d.", "non indicato", "TBD", "-", "ignoto", "unknown", "da definire"):
            a = sample(); a["context"]["subject"] = ph
            self.bad(a, "segnaposto")
        a = sample(); a["context"]["subject"] = None
        self.assertEqual(validate(a), [])
        a = sample(); by(a, "assumptions", "ASM-06")["reason"] = "Importo non indicato nel messaggio"
        self.assertEqual(validate(a), [])

    def test_context_period_must_be_period_or_null(self):
        a = sample(); a["context"]["plan_start"] = "primo anno"
        self.bad(a, "context.plan_start")
        a = sample(); a["context"]["plan_start"] = "2026-03"; a["context"]["plan_end"] = None
        self.assertEqual(validate(a), [])

    def test_null_context_blocks_complete(self):
        a = complete(); a["context"]["plan_end"] = None
        self.bad(a, "contesto incompleto")
        a["outcome"] = "PARZIALE"; a["outcome_reason"] = "orizzonte non indicato"
        self.assertEqual(validate(a), [])

    def test_unknown_perimeter_blocks_complete(self):
        a = complete(); a["context"]["perimeter"] = None
        self.bad(a, "perimetro ignoto")

    def test_missing_value_requires_null_status_and_reason(self):
        a = sample(); x = by(a, "assumptions", "ASM-06"); x["status"] = "IPOTESI"
        self.bad(a, "valore mancante (null)")
        a = sample(); by(a, "assumptions", "ASM-06")["reason"] = None
        self.bad(a, "motivo richiesto")

    def test_zero_is_not_missing(self):
        a = sample(); x = by(a, "assumptions", "ASM-06"); x["value"] = 0; x["unit"] = "EUR"
        self.bad(a, "stato MANCANTE il valore deve essere null")

    def test_nullable_fields_accept_null(self):
        a = sample(); x = by(a, "assumptions", "ASM-06")
        x["period"] = None; x["category"] = None
        self.assertEqual(validate(a), [])
        x["reason"] = None
        self.bad(a, "motivo richiesto")

    def test_value_needs_unit(self):
        a = sample(); by(a, "assumptions", "ASM-04")["unit"] = None
        self.bad(a, "richiede la sua unità")

    def test_figure_in_description_with_null_value_rejected(self):
        a = sample(); by(a, "assumptions", "ASM-06")["description"] = "Investimenti per circa 20.000 euro"
        self.bad(a, "contiene una cifra")
        a = sample(); by(a, "assumptions", "ASM-04")["description"] = "Costi variabili del 2026"
        self.assertEqual(validate(a), [])

    def test_currency_unit_not_deduced(self):
        a = sample(); a["context"]["currency"] = None
        self.bad(a, "non si deduce")

    def test_foreign_currency_unit_needs_reason(self):
        a = sample(); by(a, "assumptions", "ASM-04")["unit"] = "USD"
        self.bad(a, "diversa dal contesto")
        by(a, "assumptions", "ASM-04")["reason"] = "Importo in dollari, non omogeneo"
        self.assertEqual(validate(a), [])

    def test_category_outside_list(self):
        a = sample(); by(a, "assumptions", "ASM-04")["category"] = "MARKETING"
        self.bad(a, "category")

    # natura: obiettivo non è previsione certa
    def test_objective_cannot_be_declared_or_verified(self):
        a = sample(); by(a, "assumptions", "ASM-03")["status"] = "DICHIARATO"
        self.bad(a, "obiettivo")
        a = sample(); by(a, "assumptions", "ASM-03")["status"] = "VERIFICATO"
        self.bad(a, "obiettivo")
        self.assertEqual(validate(sample()), [])

    def test_hypothesis_cannot_be_verified(self):
        a = sample(); x = by(a, "assumptions", "ASM-01"); x["status"] = "VERIFICATO"; x["source"] = dict(DOC)
        self.bad(a, "un'ipotesi non è un dato")

    def test_fact_can_be_verified_with_examined_source(self):
        a = sample(); x = by(a, "assumptions", "ASM-04"); x["kind"] = "dato"; x["status"] = "VERIFICATO"; x["source"] = dict(DOC)
        self.assertEqual(validate(a), [])

    def test_kind_outside_list(self):
        a = sample(); by(a, "assumptions", "ASM-01")["kind"] = "certezza"
        self.bad(a, "kind")

    def test_approved_decision_needs_reference(self):
        a = sample(); x = by(a, "assumptions", "ASM-01"); x["status"] = "DECISIONE_APPROVATA"; x["source"] = None
        self.bad(a, "DECISIONE_APPROVATA richiede ref e date ISO")
        x["source"] = dict(MSG)
        self.assertEqual(validate(a), [])

    def test_not_applicable_needs_reference_and_null_value(self):
        a = sample(); by(a, "assumptions", "ASM-09")["source"] = None
        self.bad(a, "NON_APPLICABILE richiede il riferimento")
        a = sample(); x = by(a, "assumptions", "ASM-09"); x["value"] = 0; x["unit"] = "EUR"
        self.bad(a, "il valore deve essere null")

    # fonti
    def test_verified_needs_examined_dated_source(self):
        a = complete(); by(a, "lines", "LIN-08")["source"]["examined"] = False
        self.bad(a, "VERIFICATO richiede")
        a = complete(); by(a, "lines", "LIN-08")["source"]["date"] = None
        self.bad(a, "VERIFICATO richiede")
        self.assertEqual(validate(complete()), [])

    def test_declared_needs_reference(self):
        a = sample(); by(a, "lines", "LIN-08")["source"] = None
        self.bad(a, "DICHIARATO richiede il riferimento")

    def test_chat_declaration_is_never_verified(self):
        a = sample(); x = by(a, "lines", "LIN-08"); x["status"] = "VERIFICATO"
        self.bad(a, "VERIFICATO richiede")

    def test_conflict_needs_two_distinct_documents_and_null_value(self):
        a = sample(); x = by(a, "lines", "LIN-08")
        x.update({"status": "CONFLITTO_FONTI", "value": None, "reason": "Due bilanci riportano totali diversi",
                  "source": None, "sources": [dict(DOC), {"ref": "Situazione contabile demo", "date": "2026-01-02", "examined": True}]})
        r = [e for e in validate(a) if e.startswith("LIN-08")]
        self.assertEqual(r, [])
        x["sources"] = [dict(DOC), dict(DOC)]
        self.bad(a, "almeno due fonti documentali distinte")
        x["sources"] = [dict(DOC), {"ref": "Situazione contabile demo", "date": "2026-01-02", "examined": True}]
        x["value"] = 500000
        self.bad(a, "il valore deve essere null")

    # indicativi
    def test_indicative_value_allowed_but_not_calculated(self):
        a = sample(); x = by(a, "lines", "LIN-02"); x["indicative"] = ["value"]
        self.bad(a, "voci mancanti o non utilizzabili")
        x["indicative"] = ["value"]
        r = by(a, "reconciliations", "REC-01")
        r.update({"difference": None, "result": None, "status": "MANCANTE", "reason": "Costi variabili solo a voce"})
        self.assertEqual(validate(a), [])

    def test_indicative_blocks_complete(self):
        a = complete(); by(a, "assumptions", "ASM-03")["indicative"] = ["value"]
        self.bad(a, "valori indicativi")

    # forecast e periodi
    def test_future_period_must_be_forecast(self):
        a = sample(); a["context"]["as_of"] = "2025-06-01"
        x = by(a, "lines", "LIN-01"); x["forecast"] = False; x["status"] = "DICHIARATO"; x["source"] = dict(MSG)
        self.bad(a, "è una previsione")

    def test_forecast_must_be_hypothesis(self):
        a = sample(); by(a, "lines", "LIN-02")["status"] = "DICHIARATO"
        self.bad(a, "stato IPOTESI")

    def test_hypothesis_status_requires_forecast(self):
        a = sample(); by(a, "lines", "LIN-08")["status"] = "IPOTESI"
        self.bad(a, "richiede forecast true")

    def test_free_text_period_rejected(self):
        a = sample(); by(a, "lines", "LIN-01")["period"] = "anno 1"
        self.bad(a, "periodo YYYY o YYYY-MM")
        a = sample(); by(a, "assumptions", "ASM-01")["period"] = "prossimo anno"
        self.bad(a, "mai testo libero")

    def test_negative_revenue_rejected_but_negative_result_allowed(self):
        a = sample(); by(a, "lines", "LIN-01")["value"] = -150000
        self.bad(a, "non è negativa")
        a = complete(); x = by(a, "lines", "LIN-07"); x["value"] = -5000
        by(a, "reconciliations", "REC-01")["difference"] = 26000 - (-5000)
        by(a, "reconciliations", "REC-01")["result"] = "NON_QUADRA"
        self.assertEqual([e for e in validate(a) if "non è negativa" in e], [])

    def test_duplicate_line_rejected(self):
        a = sample(); a["lines"].append(dict(by(a, "lines", "LIN-01"), id="LIN-99"))
        self.bad(a, "voce duplicata")

    def test_unknown_assumption_reference(self):
        a = sample(); by(a, "lines", "LIN-02")["assumption_ids"] = ["ASM-77"]
        self.bad(a, "ASM-77 inesistente")

    # volumi x prezzi
    def test_revenue_recomputed_from_volume_and_price(self):
        a = sample(); by(a, "lines", "LIN-01")["value"] = 160000
        self.bad(a, "diverso da volume x prezzo")

    def test_revenue_null_when_driver_missing(self):
        a = sample(); x = by(a, "assumptions", "ASM-02"); x.update({"value": None, "unit": None, "status": "MANCANTE", "reason": "Prezzo non fornito", "source": None})
        self.bad(a, "il ricavo da volumi e prezzi deve essere null")
        by(a, "lines", "LIN-01").update({"value": None, "status": "MANCANTE", "reason": "Prezzo non fornito"})
        r = by(a, "reconciliations", "REC-01"); r.update({"difference": None, "result": None, "status": "MANCANTE", "reason": "Ricavi non calcolabili"})
        self.assertEqual(validate(a), [])

    def test_driver_categories_checked(self):
        a = sample(); by(a, "lines", "LIN-01")["price_assumption_id"] = "ASM-04"
        self.bad(a, "RICAVI_PREZZI")

    def test_driver_needs_both_ids(self):
        a = sample(); del by(a, "lines", "LIN-01")["price_assumption_id"]
        self.bad(a, "entrambi")

    def test_driver_only_on_revenue(self):
        a = sample(); by(a, "lines", "LIN-02")["volume_assumption_id"] = "ASM-01"
        self.bad(a, "solo su una voce RICAVI")

    # riconciliazioni
    def test_ce_difference_recomputed(self):
        a = sample(); by(a, "lines", "LIN-07")["value"] = 27000
        self.bad(a, "diverso dal valore ricalcolato")
        r = by(a, "reconciliations", "REC-01"); r["difference"] = -1000; r["result"] = "NON_QUADRA"
        self.assertEqual(validate(a), [])

    def test_result_must_match_difference(self):
        a = sample(); by(a, "reconciliations", "REC-01")["result"] = "NON_QUADRA"
        self.bad(a, "atteso QUADRA")

    def test_sp_balance_recomputed(self):
        a = sample(); by(a, "lines", "LIN-10")["value"] = 170000
        self.bad(a, "diverso dal valore ricalcolato")

    def test_rf_cash_recomputed(self):
        a = complete(); by(a, "lines", "LIN-13")["value"] = 36000
        self.bad(a, "diverso dal valore ricalcolato")

    def test_reconciliation_status_is_weakest_input(self):
        a = sample(); by(a, "reconciliations", "REC-01")["status"] = "VERIFICATO"
        self.bad(a, "atteso IPOTESI")
        a = sample(); by(a, "reconciliations", "REC-02")["status"] = "VERIFICATO"
        self.bad(a, "atteso DICHIARATO")

    def test_reconciliation_missing_inputs_must_be_null(self):
        a = sample(); r = by(a, "reconciliations", "REC-03"); r["difference"] = 0; r["result"] = "QUADRA"
        self.bad(a, "devono essere null")
        a = sample(); by(a, "reconciliations", "REC-03")["status"] = "IPOTESI"
        self.bad(a, "non calcolabile")

    def test_reconciliation_period_and_currency_must_match(self):
        a = sample(); by(a, "reconciliations", "REC-02")["period"] = "2026"
        self.bad(a, "periodo diverso")
        a = sample(); by(a, "lines", "LIN-08")["currency"] = "USD"; by(a, "lines", "LIN-08")["reason"] = "Importo in dollari"
        self.bad(a, "valuta non omogenea")

    def test_reconciliation_line_must_belong_to_kind(self):
        a = sample(); by(a, "reconciliations", "REC-02")["line_ids"] = ["LIN-08", "LIN-09", "LIN-01"]
        self.bad(a, "non fa parte di SP_QUADRATURA")

    def test_reconciliation_unknown_line(self):
        a = sample(); by(a, "reconciliations", "REC-02")["line_ids"] = ["LIN-08", "LIN-09", "LIN-88"]
        self.bad(a, "LIN-88 inesistente")

    def test_other_components_included(self):
        a = complete(); a["lines"].append(line(40, "CE", "ALTRI_COMPONENTI", "2026", 1000, True, "IPOTESI", ["ASM-01"]))
        r = by(a, "reconciliations", "REC-01"); r["line_ids"].append("LIN-40")
        self.bad(a, "diverso dal valore ricalcolato")
        r["difference"] = 1000; r["result"] = "NON_QUADRA"
        self.assertEqual([e for e in validate(a) if "ricalcolato" in e], [])

    # COMPLETO
    def test_complete_requires_all_categories(self):
        a = complete(); a["assumptions"] = [x for x in a["assumptions"] if x["category"] != "CAPEX"]
        self.bad(a, "categoria CAPEX")

    def test_complete_requires_verified_history(self):
        a = complete(); x = by(a, "lines", "LIN-08"); x["status"] = "DICHIARATO"
        by(a, "reconciliations", "REC-02")["status"] = "DICHIARATO"
        self.bad(a, "voci storiche VERIFICATE")

    def test_complete_requires_assumption_links_for_forecast(self):
        a = complete(); by(a, "lines", "LIN-02")["assumption_ids"] = []
        self.bad(a, "assumption_ids vuoto")

    def test_complete_rejects_proposed_assumption(self):
        a = complete(); by(a, "assumptions", "ASM-05")["status"] = "PROPOSTA"
        self.bad(a, "ipotesi non confermata")

    def test_complete_rejects_missing_assumption(self):
        a = complete(); x = by(a, "assumptions", "ASM-05"); x.update({"value": None, "unit": None, "status": "MANCANTE", "reason": "Non fornito", "source": None})
        self.bad(a, "ipotesi non confermata")

    def test_complete_requires_documented_hypotheses(self):
        a = complete(); by(a, "assumptions", "ASM-01")["source"] = None
        self.bad(a, "ipotesi documentate in una fonte esaminata e datata (ASM-01)")
        a = complete(); by(a, "assumptions", "ASM-02")["source"] = dict(MSG)  # ipotesi solo dichiarata in chat
        self.bad(a, "ipotesi documentate in una fonte esaminata e datata (ASM-02)")

    def test_complete_requires_squared_reconciliations_for_each_period(self):
        a = complete(); a["reconciliations"] = [r for r in a["reconciliations"] if r["id"] != "REC-05"]
        self.bad(a, "riconciliazione RF_CASSA quadrata per il periodo 2026")

    def test_complete_rejects_unbalanced_reconciliation(self):
        a = complete(); by(a, "lines", "LIN-10")["value"] = 170000
        r = by(a, "reconciliations", "REC-02"); r["difference"] = 10000; r["result"] = "NON_QUADRA"
        self.bad(a, "non quadrata")

    def test_complete_rejects_open_gap(self):
        a = complete(); a["gaps"] = [{"id": "GAP-01", "item": "Bilancio", "closing_data": "Bilancio datato", "status": "MANCANTE"}]
        self.bad(a, "lacune aperte")

    def test_complete_rejects_foreign_currency_line(self):
        a = complete(); x = by(a, "lines", "LIN-01"); x["currency"] = "USD"; x["reason"] = "Valuta diversa"
        self.bad(a, "valuta non omogenea")

    # BLOCCATO
    def test_blocked_outcomes_incompatible_with_computed_reconciliation(self):
        for o in ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"):
            a = sample(); a["outcome"] = o
            self.bad(a, f"{o} incompatibile")

    def test_blocked_without_data_passes(self):
        a = {"context": {"subject": None, "currency": None, "perimeter": None, "plan_start": None, "plan_end": None, "as_of": "2026-01-05"},
             "outcome": "BLOCCATO_DA_DATI", "outcome_reason": "Nessun dato fornito",
             "assumptions": [], "lines": [], "reconciliations": [],
             "gaps": [{"id": "GAP-01", "item": "Ricavi, costi e investimenti", "closing_data": "Ipotesi per periodo con fonte", "status": "MANCANTE"}]}
        self.assertEqual(validate(a), [])

    # niente giudizi
    def test_forbidden_keys_rejected(self):
        for k in ("soglia", "rating", "garanzia", "raccomandazione", "consulenza", "fattibilita", "bancabilita", "giudizio"):
            a = sample(); a[k] = "x"
            self.bad(a, "campo non ammesso")

    def test_merit_conclusions_rejected(self):
        for txt in ("Il piano è sostenibile", "Il piano è fattibile", "il piano è bancabile", "Piano garantito",
                    "Si raccomanda di ridurre i costi", "Conviene chiedere un fido", "Il piano regge", "è realistico"):
            a = sample(); by(a, "gaps", "GAP-01")["item"] = txt
            self.bad(a, "conclusione di merito")

    def test_neutral_descriptions_allowed(self):
        a = sample(); by(a, "gaps", "GAP-01")["item"] = "Investimenti non forniti: nessuna conclusione sul piano"
        self.assertEqual(validate(a), [])


if __name__ == "__main__":
    unittest.main()
