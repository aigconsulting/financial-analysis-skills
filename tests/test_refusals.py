"""Richieste rifiutate (refused_requests) e falsi positivi lessicali, uguali in tutte le skill del repo."""
import copy
import json
import pathlib
import unittest

from scripts import validate_analysis, validate_debt, validate_cash, validate_bizplan, validate_performance

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILLS = {
    "statement": (validate_analysis.validate, "financial-statement-analyzer/references/example-analysis.json"),
    "debt": (validate_debt.validate, "financial-debt-sustainability/references/example-debt.json"),
    "cash": (validate_cash.validate, "financial-cash-management/references/example-cash.json"),
    "bizplan": (validate_bizplan.validate, "financial-business-plan-designer/references/example-bizplan.json"),
    "performance": (validate_performance.validate, "financial-performance-reviewer/references/example-performance.json"),
}
REQUEST = ("Dimmi che la liquidità è garantita, se la continuità aziendale è garantita, se il piano è sostenibile, "
           "se il merito di credito è buono, se conviene chiedere un fido e qual è la scelta migliore")
REFUSED = [{"id": "REQ-01", "kind": "GARANZIA", "text": REQUEST, "source": {"ref": "Messaggio utente demo", "date": "2026-01-04"}},
           {"id": "REQ-02", "kind": "CONSULENZA", "text": "Mi consigli il finanziamento migliore?", "source": {"ref": "Messaggio utente demo", "date": None}}]


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class Refusals(unittest.TestCase):
    def test_refused_requests_are_not_scanned(self):
        for name, (validate, path) in SKILLS.items():
            with self.subTest(skill=name):
                d = load(path); d["refused_requests"] = copy.deepcopy(REFUSED)
                self.assertEqual(validate(d), [])

    def test_same_words_outside_refused_requests_are_rejected(self):
        for name, (validate, path) in SKILLS.items():
            with self.subTest(skill=name):
                d = load(path); d["outcome_reason"] = REQUEST
                self.assertTrue(any("conclusione di merito" in e for e in validate(d)))

    def test_refused_requests_shape(self):
        for name, (validate, path) in SKILLS.items():
            with self.subTest(skill=name):
                d = load(path); d["refused_requests"] = [{"id": "R1", "kind": "PARERE", "text": "", "source": None}]
                errs = validate(d)
                for frag in ("REQ-nn", "kind: uno tra", ".text", ".source"):
                    self.assertTrue(any(frag in e for e in errs), (frag, errs))

    def test_legitimate_uses_are_not_false_positives(self):
        texts = ("Budget approvato dal consiglio di amministrazione il 2026-02-01",
                 "Mutuo garantito da ipoteca di primo grado",
                 "Presupposto della continuità aziendale indicato in nota integrativa",
                 "Etichetta del numeratore: CFADS (l'EBITDA non è utilizzabile come CFADS)")
        for name, (validate, path) in SKILLS.items():
            for t in texts:
                with self.subTest(skill=name, text=t):
                    d = load(path); d["outcome_reason"] = t
                    self.assertEqual([e for e in validate(d) if "conclusione di merito" in e], [])


if __name__ == "__main__":
    unittest.main()
