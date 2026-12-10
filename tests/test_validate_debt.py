import copy
import json
import pathlib
import subprocess
import sys
import unittest

from scripts.validate_debt import validate, STATUSES, OUTCOMES

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "financial-debt-sustainability" / "references" / "example-debt.json"


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def ind(doc, iid):
    return next(i for i in doc["indicators"] if i["id"] == iid)


class ValidateDebt(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_passes(self):
        self.assertEqual(validate(sample()), [])

    def test_cli_on_example(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_debt.py"), str(EXAMPLE)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_dscr_recomputed(self):
        a = sample(); ind(a, "IND-01")["value"] = 1.5
        self.bad(a, "diverso dal valore ricalcolato")

    def test_interest_coverage_recomputed(self):
        a = sample(); ind(a, "IND-02")["value"] = 2.0
        self.bad(a, "diverso dal valore ricalcolato")

    def test_non_positive_denominator(self):
        a = sample(); i = ind(a, "IND-01"); i["inputs"]["denominator"] = 0
        self.bad(a, "denominatore non positivo")
        i["value"] = None; i["status"] = "NON_APPLICABILE"; i["reason"] = "servizio del debito nullo nel periodo"; i["source"] = None
        self.assertEqual(validate(a), [])

    def test_missing_input_is_null_not_zero(self):
        a = sample(); i = ind(a, "IND-04"); i["value"] = 0
        self.bad(a, "deve essere null (non 0)")
        i["value"] = None; i["status"] = "DICHIARATO"
        self.bad(a, "richiesti status MANCANTE")

    def test_zero_input_not_accepted_as_missing(self):
        a = sample(); ind(a, "IND-04")["inputs"]["numerator"] = 0
        self.bad(a, "diverso dal valore ricalcolato")

    def test_dscr_numerator_must_be_cfads(self):
        a = sample(); ind(a, "IND-01")["inputs_labels"]["numerator"] = "EBITDA"
        self.bad(a, "CFADS (non EBITDA)")

    def test_ebitda_needs_reconciliation(self):
        a = sample(); ind(a, "IND-03")["reconciliation_id"] = None
        self.bad(a, "EBITDA solo con reconciliation_id")

    def test_leverage_on_ebitda_needs_reconciliation(self):
        a = sample(); ind(a, "IND-04")["reconciliation_id"] = "REC-99"
        self.bad(a, "EBITDA solo con reconciliation_id")

    def test_verified_needs_examined_dated_source(self):
        a = sample(); ind(a, "IND-02")["source"]["examined"] = False
        self.bad(a, "fonte esaminata e datata")
        a = sample(); ind(a, "IND-02")["source"]["date"] = "n.d."
        self.bad(a, "fonte esaminata e datata")

    def test_declared_needs_source_ref(self):
        a = sample(); ind(a, "IND-01")["source"] = None
        self.bad(a, "riferimento alla fonte")

    def test_debt_null_field_requires_missing_status(self):
        a = sample(); a["debts"][1]["status"] = "VERIFICATO"
        self.bad(a, "stati ammessi: MANCANTE")
        a = sample(); a["debts"][1]["reason"] = None
        self.bad(a, "motivo richiesto")

    def test_debt_text_in_numeric_field_rejected(self):
        a = sample(); a["debts"][1]["rate"] = "n.d."
        self.bad(a, "segnaposto")

    def test_placeholder_rejected(self):
        a = sample(); a["context"]["subject"] = "TBD"
        self.bad(a, "segnaposto")

    def test_covenant_limit_missing(self):
        a = sample(); a["covenants"][0]["status"] = "DICHIARATO"
        self.bad(a, "stati ammessi: MANCANTE")

    def test_forbidden_keys(self):
        for key in ("soglia", "threshold", "rating", "giudizio_creditizio", "merito_creditizio",
                    "sostenibile_garantito", "ammissibilita_credito"):
            a = sample(); ind(a, "IND-01")[key] = "x"
            self.bad(a, "campo non ammesso")

    def test_forbidden_phrase(self):
        a = sample(); a["outcome_reason"] = "Debito sostenibile garantito"
        self.bad(a, "sostenibile garantito")

    def test_outcome_reason_required(self):
        a = sample(); a.pop("outcome_reason")
        self.bad(a, "outcome_reason")

    def test_complete_incompatible_with_unknown_perimeter(self):
        a = sample(); a["outcome"] = "COMPLETO"; a["outcome_reason"] = None; a["context"]["perimeter"] = None
        self.bad(a, "incompatibile con perimetro ignoto")
        a["context"]["perimeter"] = "ignoto"
        self.bad(a, "incompatibile con perimetro ignoto")
        a = sample(); a["context"]["perimeter"] = None
        self.assertEqual(validate(a), [])  # PARZIALE con perimetro ignoto è ammesso

    def test_status_error_lists_vocabulary(self):
        a = sample(); ind(a, "IND-01")["status"] = "STATO_INESISTENTE"
        errs = validate(a)
        msg = next(e for e in errs if "fuori dal vocabolario" in e)
        for s in STATUSES:
            self.assertIn(s, msg)

    def test_outcome_error_lists_outcomes(self):
        a = sample(); a["outcome"] = "FATTO"
        msg = next(e for e in validate(a) if e.startswith("outcome:"))
        for o in OUTCOMES:
            self.assertIn(o, msg)

    def test_amount_null_needs_reason(self):
        a = sample(); i = ind(a, "IND-03"); i["value"] = None
        self.bad(a, "valore null")

    def test_duplicate_ids_and_context(self):
        a = sample(); a["indicators"][1]["id"] = "IND-01"
        self.bad(a, "id duplicato")
        a = sample(); a["context"]["currency"] = ""
        self.bad(a, "context.currency")


if __name__ == "__main__":
    unittest.main()
