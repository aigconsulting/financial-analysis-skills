"""Confine fra gli esiti, uguale in tutte le skill del repo (sezione Esiti di ogni SKILL.md, scripts/common.py)."""
import copy
import json
import pathlib
import unittest

from scripts import validate_analysis, validate_debt, validate_cash, validate_bizplan, validate_performance
from scripts.common import outcome_ok

ROOT = pathlib.Path(__file__).resolve().parents[1]
CTX = {"subject": "Azienda demo SRL", "currency": "EUR", "period": "2025", "perimeter": "individuale", "as_of": "2026-03-01"}
SKILLS = {
    "statement": (validate_analysis.validate, "financial-statement-analyzer/references/example-analysis.json",
                  {"context": dict(CTX), "reconciliations": [], "indicators": []}),
    "debt": (validate_debt.validate, "financial-debt-sustainability/references/example-debt.json",
             {"context": dict(CTX), "debts": [], "covenants": [], "reconciliations": [], "indicators": [], "gaps": []}),
    "cash": (validate_cash.validate, "financial-cash-management/references/example-cash.json",
             {"context": dict(CTX, horizon={"start": "2026-01-01", "end": "2026-01-31"}), "balances": [], "flows": [],
              "positions": [], "reconciliations": [], "gaps": []}),
    "bizplan": (validate_bizplan.validate, "financial-business-plan-designer/references/example-bizplan.json",
                {"context": {"subject": "Azienda demo SRL", "currency": "EUR", "perimeter": "individuale", "plan_start": "2026",
                             "plan_end": "2026", "as_of": "2026-03-01"}, "assumptions": [], "lines": [], "reconciliations": [], "gaps": []}),
    "performance": (validate_performance.validate, "financial-performance-reviewer/references/example-performance.json",
                    {"context": dict(CTX), "inputs": [], "indicators": [], "comparisons": [], "reconciliations": [], "evidence_gaps": []}),
}


def outcome_errors(validate, doc):
    return [e for e in validate(doc) if e.startswith("outcome")]


class Outcomes(unittest.TestCase):
    def test_no_result_means_blocked_by_data(self):
        for name, (validate, _, empty) in SKILLS.items():
            with self.subTest(skill=name):
                d = copy.deepcopy(empty); d["outcome_reason"] = "dati mancanti"
                d["outcome"] = "BLOCCATO_DA_DATI"
                self.assertEqual(outcome_errors(validate, d), [])
                d["outcome"] = "PARZIALE"
                self.assertTrue(any("PARZIALE richiede almeno un risultato" in e for e in outcome_errors(validate, d)))
                d["outcome"] = "BLOCCATO_DA_FONTI"
                self.assertTrue(any("solo con un dato essenziale in CONFLITTO_FONTI" in e for e in outcome_errors(validate, d)))

    def test_results_exclude_blocked(self):
        for name, (validate, path, _) in SKILLS.items():
            with self.subTest(skill=name):
                d = json.loads((ROOT / path).read_text(encoding="utf-8"))
                self.assertEqual(validate(d), [])
                d["outcome"] = "BLOCCATO_DA_DATI"
                self.assertTrue(any("incompatibile con risultati calcolati" in e for e in outcome_errors(validate, d)))

    def test_common_rules(self):
        errs = []
        self.assertEqual(outcome_ok({"outcome": "PARZIALE", "outcome_reason": "x"}, errs, ["IND-01"], []), "PARZIALE")
        self.assertEqual(errs, [])
        outcome_ok({"outcome": "BLOCCATO_DA_FONTI", "outcome_reason": "x"}, errs, [], ["CAS-01"])
        self.assertEqual(errs, [])
        outcome_ok({"outcome": "COMPLETO"}, errs, [], [])
        self.assertTrue(any("COMPLETO richiede almeno un risultato" in e for e in errs))
        errs = []
        outcome_ok({"outcome": "PARZIALE"}, errs, ["X"], [])
        self.assertTrue(any("outcome_reason" in e for e in errs))
        errs = []
        outcome_ok({"outcome": "FINITO"}, errs, [], [])
        self.assertTrue(any("non valido" in e for e in errs))

    def test_engine_not_computable_on_known_inputs_is_a_result(self):
        # denominatore non positivo con input noti: risultato del motore (NON_APPLICABILE), esito PARZIALE ammesso
        d = copy.deepcopy(SKILLS["debt"][2]); d.update(outcome="PARZIALE", outcome_reason="servizio del debito zero")
        d["indicators"] = [{"id": "IND-01", "name": "DSCR", "kind": "ratio", "period": "2025", "unit": "rapporto",
                            "formula": "CFADS / servizio del debito", "inputs": {"numerator": 380000, "denominator": 0},
                            "inputs_labels": {"numerator": "CFADS", "denominator": "servizio del debito"},
                            "numerator_basis": "CFADS", "denominator_basis": "SERVIZIO_DEBITO", "value": None,
                            "status": "NON_APPLICABILE", "reason": "denominatore zero (preammortamento)",
                            "source": {"ref": "messaggio utente", "date": "2026-03-01", "examined": False}}]
        self.assertEqual(validate_debt.validate(d), [])
