import copy
import json
import pathlib
import subprocess
import sys
import unittest

from scripts.validate_performance import validate, STATUSES, OUTCOMES

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "financial-performance-reviewer" / "references" / "example-performance.json"
DOC = {"ref": "Bilancio demo (dato sintetico)", "date": "2026-03-01", "examined": True}
MSG = {"ref": "Messaggio utente demo del 2026-03-09 (dato sintetico)", "date": "2026-03-09", "examined": False}


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def by(doc, key, iid):
    return next(i for i in doc[key] if i["id"] == iid)


def inp(i, item, period, value, status="VERIFICATO", src=DOC, **extra):
    d = {"id": f"INP-{i:02d}", "item": item, "description": f"Input {item}", "period": period, "currency": "EUR",
         "value": value, "forecast": False, "status": status, "reason": None, "source": dict(src)}
    d.update(extra)
    return d


def ind(i, kind, period, n, d, value, status="VERIFICATO", pdays=None, unit="rapporto", **extra):
    x = {"id": f"IND-{i:02d}", "kind": kind, "origin": "CALCOLATO", "period": period, "forecast": False,
         "numerator_id": f"INP-{n:02d}", "denominator_id": f"INP-{d:02d}", "period_days": pdays, "value": value,
         "declared_value": None, "unit": unit, "status": status, "reason": None}
    x.update(extra)
    return x


def complete():
    return {
        "context": {"subject": "Azienda demo SRL", "currency": "EUR", "period": "2025", "perimeter": "individuale", "as_of": "2026-03-10"},
        "outcome": "COMPLETO", "outcome_reason": None,
        "inputs": [inp(1, "UTILE_NETTO", "2025", 24000), inp(2, "PATRIMONIO_NETTO_MEDIO", "2025", 192000),
                   inp(3, "UTILE_NETTO", "2024", 20000), inp(4, "PATRIMONIO_NETTO_MEDIO", "2024", 160000),
                   inp(5, "CREDITI_COMMERCIALI_MEDI", "2025", 50000), inp(6, "RICAVI_A_CREDITO", "2025", 365000)],
        "indicators": [ind(1, "ROE", "2025", 1, 2, 0.125), ind(2, "ROE", "2024", 3, 4, 0.125),
                       ind(3, "DSO", "2025", 5, 6, 50.0, pdays=365, unit="giorni")],
        "comparisons": [{"id": "CMP-01", "indicator_id": "IND-01", "against": "PERIODO_PRECEDENTE", "reference_indicator_id": "IND-02",
                         "benchmark": None, "delta": 0.0, "direction": "UGUALE", "status": "VERIFICATO", "reason": None}],
        "reconciliations": [], "evidence_gaps": [],
    }


class ValidatePerformance(unittest.TestCase):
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
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_performance.py"), str(EXAMPLE)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("PASS", r.stdout)

    def test_cli_fails_on_bad_file(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_performance.py"), str(ROOT / "nonesiste.json")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)

    # vocabolario ed esiti
    def test_status_outside_vocabulary(self):
        a = sample(); by(a, "inputs", "INP-01")["status"] = "CONFERMATO"
        self.bad(a, "fuori dal vocabolario")

    def test_outcome_outside_vocabulary(self):
        a = sample(); a["outcome"] = "FALLITO"
        self.bad(a, "non valido; esiti ammessi")

    def test_outcome_needs_reason(self):
        a = sample(); a["outcome_reason"] = None
        self.bad(a, "outcome_reason")
        a["outcome_reason"] = "Dati parziali"
        self.assertEqual(validate(a), [])

    # null-friendly
    def test_placeholder_only_as_whole_value(self):
        for ph in ("n.d.", "non indicato", "TBD", "-", "ignoto", "unknown", "da definire"):
            a = sample(); a["context"]["subject"] = ph
            self.bad(a, "segnaposto")
        a = sample(); a["context"]["subject"] = None
        self.assertEqual(validate(a), [])
        a = sample(); by(a, "inputs", "INP-08")["reason"] = "Valore non indicato dall'utente"
        self.assertEqual(validate(a), [])

    def test_context_period_not_free_text(self):
        a = sample(); a["context"]["period"] = "ultimo esercizio"
        self.bad(a, "context.period")
        a["context"]["period"] = None
        self.assertEqual(validate(a), [])

    def test_null_context_blocks_complete(self):
        a = complete(); a["context"]["period"] = None
        self.bad(a, "contesto incompleto")
        a = complete(); a["context"]["perimeter"] = None
        self.bad(a, "perimetro ignoto")

    def test_missing_value_needs_status_and_reason(self):
        a = sample(); by(a, "inputs", "INP-08")["status"] = "DICHIARATO"
        self.bad(a, "valore mancante (null)")
        a = sample(); by(a, "inputs", "INP-08")["reason"] = None
        self.bad(a, "motivo richiesto")

    def test_zero_is_not_missing(self):
        a = sample(); by(a, "inputs", "INP-08")["value"] = 0
        self.bad(a, "il valore deve essere null")

    def test_figure_in_description_with_null_value(self):
        a = sample(); by(a, "inputs", "INP-08")["description"] = "Ricavi a credito per circa 300.000 euro"
        self.bad(a, "contiene una cifra")

    def test_null_period_allowed_with_reason(self):
        a = sample(); x = by(a, "inputs", "INP-08"); x["period"] = None
        self.assertEqual([e for e in validate(a) if e.startswith("INP-08")], [])
        x["reason"] = None
        self.bad(a, "motivo richiesto")

    def test_free_text_period_rejected(self):
        a = sample(); by(a, "inputs", "INP-01")["period"] = "anno scorso"
        self.bad(a, "mai testo libero")

    # fonti
    def test_verified_needs_examined_dated_source(self):
        a = complete(); by(a, "inputs", "INP-01")["source"]["examined"] = False
        self.bad(a, "VERIFICATO richiede")
        a = complete(); by(a, "inputs", "INP-01")["source"]["date"] = None
        self.bad(a, "VERIFICATO richiede")

    def test_declared_needs_reference(self):
        a = sample(); by(a, "inputs", "INP-01")["source"] = None
        self.bad(a, "DICHIARATO richiede il riferimento")

    def test_chat_declaration_is_never_verified(self):
        a = sample(); by(a, "inputs", "INP-01")["status"] = "VERIFICATO"
        self.bad(a, "VERIFICATO richiede")

    def test_conflict_needs_two_documents_and_null_value(self):
        a = sample(); x = by(a, "inputs", "INP-01")
        x.update({"status": "CONFLITTO_FONTI", "value": None, "reason": "Due bilanci riportano utili diversi", "source": None,
                  "sources": [dict(DOC), {"ref": "Bilancio consolidato demo", "date": "2026-03-02", "examined": True}]})
        self.assertEqual([e for e in validate(a) if e.startswith("INP-01")], [])
        x["sources"] = [dict(DOC), dict(DOC)]
        self.bad(a, "almeno due fonti documentali distinte")
        x["sources"] = [dict(DOC), {"ref": "Bilancio consolidato demo", "date": "2026-03-02", "examined": True}]; x["value"] = 24000
        self.bad(a, "il valore deve essere null")

    def test_indicative_value_not_calculated(self):
        a = sample(); x = by(a, "inputs", "INP-01"); x["indicative"] = ["value"]
        self.bad(a, "valore null, indicativo")
        a = complete(); by(a, "inputs", "INP-01")["indicative"] = ["value"]
        by(a, "inputs", "INP-01")["status"] = "DICHIARATO"
        self.bad(a, "valori indicativi")

    def test_foreign_currency_input_needs_reason_and_is_not_calculated(self):
        a = sample(); x = by(a, "inputs", "INP-01"); x["currency"] = "USD"
        self.bad(a, "valuta diversa dal contesto")
        x["reason"] = "Importo in dollari"
        self.bad(a, "valuta non omogenea")

    # indicatori calcolati
    def test_ratio_recomputed(self):
        a = sample(); by(a, "indicators", "IND-01")["value"] = 0.2
        self.bad(a, "diverso dal valore ricalcolato")

    def test_days_recomputed(self):
        a = complete(); by(a, "indicators", "IND-03")["value"] = 60.0
        self.bad(a, "diverso dal valore ricalcolato")

    def test_days_need_period_days(self):
        a = complete(); by(a, "indicators", "IND-03")["period_days"] = None
        self.bad(a, "period_days non indicato")
        a = complete(); by(a, "indicators", "IND-03")["period_days"] = 0
        self.bad(a, "intero positivo")

    def test_period_days_only_for_days_kinds(self):
        a = sample(); by(a, "indicators", "IND-01")["period_days"] = 365
        self.bad(a, "solo per DSO, DIO e DPO")

    def test_nonpositive_denominator_not_computable(self):
        a = complete(); by(a, "inputs", "INP-02")["value"] = 0
        self.bad(a, "il valore deve essere null")
        x = by(a, "indicators", "IND-01"); x.update({"value": None, "status": "NON_APPLICABILE", "reason": "Patrimonio netto medio nullo"})
        self.assertEqual([e for e in validate(a) if e.startswith("IND-01")], [])

    def test_negative_denominator_not_computable(self):
        a = complete(); by(a, "inputs", "INP-02")["value"] = -1000
        self.bad(a, "il valore deve essere null")

    def test_missing_input_gives_null_indicator(self):
        a = sample(); by(a, "indicators", "IND-04")["value"] = 0
        self.bad(a, "il valore deve essere null")
        a = sample(); by(a, "indicators", "IND-04")["status"] = "DICHIARATO"
        self.bad(a, "richiesti stato MANCANTE o NON_APPLICABILE")
        a = sample(); by(a, "indicators", "IND-04")["reason"] = None
        self.bad(a, "richiesti stato MANCANTE o NON_APPLICABILE")

    def test_status_is_weakest_input(self):
        a = complete(); by(a, "inputs", "INP-01").update({"status": "DICHIARATO", "source": dict(MSG)})
        self.bad(a, "atteso DICHIARATO")

    def test_wrong_input_item_rejected(self):
        a = sample(); by(a, "indicators", "IND-01")["denominator_id"] = "INP-06"
        self.bad(a, "per ROE serve PATRIMONIO_NETTO_MEDIO")

    def test_unknown_input_rejected(self):
        a = sample(); by(a, "indicators", "IND-01")["numerator_id"] = "INP-99"
        self.bad(a, "inesistente")

    def test_period_mismatch_rejected(self):
        a = sample(); by(a, "indicators", "IND-01")["numerator_id"] = "INP-03"
        self.bad(a, "periodo di INP-03 diverso")

    def test_wrong_unit_rejected(self):
        a = sample(); by(a, "indicators", "IND-04")["unit"] = "rapporto"
        self.bad(a, "l'unità è 'giorni'")

    def test_kind_origin_checks(self):
        a = sample(); by(a, "indicators", "IND-01")["kind"] = "EBITDA"
        self.bad(a, "kind")
        a = sample(); by(a, "indicators", "IND-01")["origin"] = "STIMATO"
        self.bad(a, "CALCOLATO oppure DICHIARATO")

    def test_scenario_indicator_is_hypothesis(self):
        a = complete()
        a["inputs"].append(inp(7, "UTILE_NETTO", "2025", 18000, status="IPOTESI", forecast=True, scenario="stress", source=MSG))
        a["indicators"].append(ind(4, "ROE", "2025", 7, 2, 0.09375, status="VERIFICATO", scenario="stress", forecast=True))
        self.bad(a, "atteso IPOTESI")
        by(a, "indicators", "IND-04")["status"] = "IPOTESI"
        self.assertEqual([e for e in validate(a) if e.startswith("IND-04")], [])

    def test_scenario_input_forbidden_in_base_indicator(self):
        a = complete()
        a["inputs"].append(inp(7, "UTILE_NETTO", "2025", 18000, status="IPOTESI", forecast=True, scenario="stress", source=MSG))
        a["indicators"].append(ind(4, "ROE", "2025", 7, 2, 0.09375, status="IPOTESI", forecast=True))
        self.bad(a, "appartiene allo scenario")

    def test_forecast_input_rules(self):
        a = sample(); by(a, "inputs", "INP-01")["forecast"] = True
        self.bad(a, "ha stato IPOTESI")
        a = sample(); by(a, "inputs", "INP-01")["period"] = "2027"
        self.bad(a, "è una previsione")

    def test_calculated_forecast_flag(self):
        a = complete()
        a["inputs"].append(inp(7, "UTILE_NETTO", "2025", 18000, status="IPOTESI", forecast=True, source=MSG))
        a["indicators"].append(ind(4, "ROE", "2025", 7, 2, 0.09375, status="IPOTESI", forecast=False))
        self.bad(a, "forecast: true richiesto")

    # indicatori dichiarati
    def test_declared_indicator_keeps_value_in_declared_value(self):
        a = sample(); by(a, "indicators", "IND-05")["value"] = 0.05
        self.bad(a, "non è calcolato")
        a = sample(); by(a, "indicators", "IND-05")["declared_value"] = None
        self.bad(a, "declared_value")

    def test_declared_indicator_status_rules(self):
        a = sample(); by(a, "indicators", "IND-05")["status"] = "VERIFICATO"
        self.bad(a, "VERIFICATO richiede")
        x = by(a, "indicators", "IND-05"); x["declared_value"]["source"] = dict(DOC)
        self.assertEqual([e for e in validate(a) if e.startswith("IND-05")], [])
        a = sample(); by(a, "indicators", "IND-05")["declared_value"]["source"] = None
        self.bad(a, "DICHIARATO richiede il riferimento")
        a = sample(); by(a, "indicators", "IND-05")["status"] = "IPOTESI"
        self.bad(a, "richiede forecast true o uno scenario")

    def test_declared_value_only_on_declared_indicators(self):
        a = sample(); by(a, "indicators", "IND-01")["declared_value"] = {"value": 0.1, "source": dict(MSG)}
        self.bad(a, "solo per indicatori DICHIARATO")

    # confronti
    def test_delta_recomputed(self):
        a = sample(); by(a, "comparisons", "CMP-01")["delta"] = 0.5
        self.bad(a, "diverso dal valore ricalcolato")

    def test_direction_recomputed(self):
        a = sample(); by(a, "comparisons", "CMP-01")["direction"] = "INFERIORE"
        self.bad(a, "atteso SUPERIORE")
        a = sample(); by(a, "comparisons", "CMP-01")["direction"] = "MIGLIORATO"
        self.bad(a, "verso aritmetico, non un giudizio")

    def test_comparison_status_is_weakest_side(self):
        a = sample(); by(a, "comparisons", "CMP-01")["status"] = "VERIFICATO"
        self.bad(a, "atteso DICHIARATO")

    def test_previous_period_must_precede_and_same_kind(self):
        a = sample(); c = by(a, "comparisons", "CMP-01"); c["reference_indicator_id"] = "IND-03"
        self.bad(a, "tipo diverso")
        a = sample(); c = by(a, "comparisons", "CMP-01"); c["indicator_id"], c["reference_indicator_id"] = "IND-02", "IND-01"
        self.bad(a, "deve precedere")

    def test_previous_period_same_form(self):
        a = sample(); by(a, "indicators", "IND-02")["period"] = "2024-12"
        self.bad(a, "stessa forma")

    def test_comparison_not_computable_when_value_missing(self):
        a = sample()
        a["indicators"].append({"id": "IND-06", "kind": "DSO", "origin": "CALCOLATO", "period": "2024", "forecast": False,
                                "numerator_id": "INP-07", "denominator_id": "INP-08", "period_days": 365, "value": None,
                                "declared_value": None, "unit": "giorni", "status": "MANCANTE", "reason": "Input mancanti"})
        by(a, "inputs", "INP-07")["period"] = "2024"; by(a, "inputs", "INP-08")["period"] = "2024"
        a["comparisons"].append({"id": "CMP-03", "indicator_id": "IND-04", "against": "PERIODO_PRECEDENTE", "reference_indicator_id": "IND-06",
                                 "benchmark": None, "delta": 0, "direction": "UGUALE", "status": "MANCANTE", "reason": "Valori mancanti"})
        self.bad(a, "delta e direction devono essere null")
        c = by(a, "comparisons", "CMP-03"); c["delta"] = None; c["direction"] = None
        self.assertEqual([e for e in validate(a) if e.startswith("CMP-03")], [])

    def test_benchmark_not_homogeneous_not_compared(self):
        a = sample(); c = by(a, "comparisons", "CMP-02"); c["delta"] = 0.1667; c["direction"] = "SUPERIORE"
        self.bad(a, "delta e direction devono essere null")

    def test_benchmark_homogeneous_is_compared(self):
        a = sample(); c = by(a, "comparisons", "CMP-02"); c["benchmark"]["homogeneous"] = True
        c.update({"delta": 200000 / 120000 - 1.5, "direction": "SUPERIORE", "status": "DICHIARATO", "reason": None})
        self.assertEqual([e for e in validate(a) if e.startswith("CMP-02")], [])

    def test_benchmark_examined_source_rank(self):
        a = sample(); c = by(a, "comparisons", "CMP-02"); c["benchmark"]["homogeneous"] = True
        c["benchmark"]["source"]["examined"] = True
        c.update({"delta": 200000 / 120000 - 1.5, "direction": "SUPERIORE", "status": "VERIFICATO", "reason": None})
        self.bad(a, "atteso DICHIARATO")

    def test_benchmark_needs_documented_source_and_same_kind(self):
        a = sample(); by(a, "comparisons", "CMP-02")["benchmark"]["source"] = None
        self.bad(a, "documento citato")
        a = sample(); by(a, "comparisons", "CMP-02")["benchmark"]["kind"] = "ROE"
        self.bad(a, "confronto non omogeneo")

    def test_scenario_base_comparison(self):
        a = complete()
        a["inputs"].append(inp(7, "UTILE_NETTO", "2025", 18000, status="IPOTESI", forecast=True, scenario="stress", source=MSG))
        a["indicators"].append(ind(4, "ROE", "2025", 7, 2, 0.09375, status="IPOTESI", scenario="stress", forecast=True))
        a["comparisons"].append({"id": "CMP-02", "indicator_id": "IND-04", "against": "SCENARIO_BASE", "reference_indicator_id": "IND-01",
                                 "benchmark": None, "delta": 0.09375 - 0.125, "direction": "INFERIORE", "status": "IPOTESI", "reason": None})
        self.assertEqual([e for e in validate(a) if e.startswith("CMP-02")], [])
        by(a, "comparisons", "CMP-02")["reference_indicator_id"] = "IND-03"
        self.bad(a, "tipo diverso")

    def test_scenario_base_requires_scenario_indicator(self):
        a = complete(); a["comparisons"][0]["against"] = "SCENARIO_BASE"
        self.bad(a, "SCENARIO_BASE confronta")

    def test_comparison_unknown_indicator(self):
        a = sample(); by(a, "comparisons", "CMP-01")["indicator_id"] = "IND-77"
        self.bad(a, "inesistente")

    # lacune di evidenza
    def test_evidence_refs_must_exist(self):
        a = sample(); by(a, "evidence_gaps", "EVD-01")["refs"] = ["INP-99"]
        self.bad(a, "id esistenti")

    def test_evidence_gap_needs_closing_data(self):
        a = sample(); by(a, "evidence_gaps", "EVD-01")["closing_data"] = None
        self.bad(a, "closing_data")

    # COMPLETO
    def test_complete_requires_verified_inputs_and_indicators(self):
        a = complete(); by(a, "inputs", "INP-06").update({"status": "DICHIARATO", "source": dict(MSG)})
        self.bad(a, "input VERIFICATI")

    def test_complete_rejects_forecast_and_scenario(self):
        a = complete(); a["inputs"].append(inp(7, "UTILE_NETTO", "2025", 18000, status="IPOTESI", forecast=True, source=MSG))
        self.bad(a, "previsioni o scenari")

    def test_complete_requires_computed_verified_comparisons(self):
        a = complete(); c = a["comparisons"][0]
        c.update({"delta": None, "direction": None, "status": "DA_CONFERMARE", "reason": "Non confrontabile"})
        errs = validate(a)
        self.assertTrue(any("confronti calcolati e VERIFICATI" in e for e in errs), errs)

    def test_complete_rejects_open_evidence_gap_and_reconciliation(self):
        a = complete(); a["evidence_gaps"] = [{"id": "EVD-01", "item": "Bilancio 2023", "closing_data": "Bilancio datato", "status": "MANCANTE", "refs": []}]
        self.bad(a, "lacune di evidenza aperte")
        a = complete(); a["reconciliations"] = [{"id": "REC-01", "check": "Utile coerente con il bilancio", "status": "DA_CONFERMARE", "note": "Da fare", "source": None}]
        self.bad(a, "riconciliazione non confermata")

    def test_complete_requires_indicator(self):
        a = complete(); a["indicators"] = []; a["comparisons"] = []
        self.bad(a, "almeno un indicatore")

    def test_complete_rejects_foreign_currency(self):
        a = complete(); x = by(a, "inputs", "INP-01"); x["currency"] = "USD"; x["reason"] = "Valuta diversa"
        self.bad(a, "valuta non omogenea")

    # BLOCCATO
    def test_blocked_incompatible_with_computed_indicator(self):
        for o in ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"):
            a = sample(); a["outcome"] = o
            self.bad(a, f"{o} incompatibile")

    def test_blocked_without_data_passes(self):
        a = {"context": {"subject": None, "currency": None, "period": None, "perimeter": None, "as_of": "2026-03-10"},
             "outcome": "BLOCCATO_DA_DATI", "outcome_reason": "Nessun dato fornito",
             "inputs": [], "indicators": [], "comparisons": [], "reconciliations": [],
             "evidence_gaps": [{"id": "EVD-01", "item": "Bilanci e prospetti", "closing_data": "Bilanci datati dei periodi da confrontare", "status": "MANCANTE", "refs": []}]}
        self.assertEqual(validate(a), [])

    # niente giudizi
    def test_forbidden_keys_rejected(self):
        for k in ("soglia", "rating", "punteggio", "giudizio", "valutazione", "raccomandazione", "garanzia", "rilevanza", "severity"):
            a = sample(); a[k] = "x"
            self.bad(a, "campo non ammesso")

    def test_merit_conclusions_rejected(self):
        for txt in ("Buona performance nel 2025", "La redditività è solida", "Il risultato è migliorato", "Situazione preoccupante",
                    "Sopra la media di settore", "Risultati in linea con le attese", "Criticità sul circolante",
                    "Continuità aziendale garantita", "Si raccomanda di ridurre le scorte", "Conviene rinegoziare", "Valutazione positiva"):
            a = sample(); by(a, "evidence_gaps", "EVD-01")["item"] = txt
            self.bad(a, "conclusione di merito")

    def test_neutral_descriptions_allowed(self):
        a = sample()
        by(a, "evidence_gaps", "EVD-01")["item"] = "Ricavi a credito 2025 non forniti; il DSO resta non calcolato"
        by(a, "comparisons", "CMP-01")["reason"] = "Differenza aritmetica fra due periodi con input dichiarati"
        self.assertEqual(validate(a), [])


if __name__ == "__main__":
    unittest.main()
