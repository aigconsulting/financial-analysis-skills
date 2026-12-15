"""Tema 8: punti specifici del giudizio (incasso futuro, debito aggregato, fonti, vocabolario locale)."""
import pathlib
import unittest

from scripts import common
from tests import test_validate_cash as tc
from tests import test_validate_debt as td
from scripts.validate_cash import validate as v_cash
from scripts.validate_debt import validate as v_debt

ROOT = pathlib.Path(__file__).resolve().parents[1]


def has(errs, fragment):
    return any(fragment in e for e in errs)


class FutureIncasso(unittest.TestCase):
    def test_complete_with_settled_flows(self):
        self.assertEqual(v_cash(tc.complete()), [])

    def test_verified_flow_needs_settled(self):
        a = tc.complete(); a["flows"][0].pop("settled")
        self.assertTrue(has(v_cash(a), "richiede settled true"))

    def test_settled_flow_cannot_be_future(self):
        a = tc.complete(); a["context"]["as_of"] = "2026-01-10"
        a["context"]["horizon"] = {"start": "2026-01-01", "end": "2026-01-31"}
        errs = v_cash(a)
        self.assertTrue(has(errs, "non successiva alla data di riferimento"))

    def test_movement_after_proof_document_rejected(self):
        a = tc.complete(); a["flows"][0]["source"] = dict(tc.SRC)  # estratto del 4/1, movimento del 20/1
        self.assertTrue(has(v_cash(a), "successivo alla data del documento che lo prova"))

    def test_settled_declared_in_chat(self):
        a = tc.complete(); f = a["flows"][0]
        f.update(status="DICHIARATO", source={"ref": "Messaggio utente del 2026-02-02", "date": "2026-02-02", "examined": False})
        a["outcome"] = "PARZIALE"; a["outcome_reason"] = "Incasso dichiarato già avvenuto, non provato"
        a["positions"][0]["status"] = "DICHIARATO"; a["peak_need"]["status"] = "DICHIARATO"
        self.assertEqual(v_cash(a), [])

    def test_settled_is_not_forecast(self):
        a = tc.complete(); a["flows"][0]["forecast"] = True
        self.assertTrue(has(v_cash(a), "non è una previsione"))


class AggregateDebt(unittest.TestCase):
    def test_aggregate_debt(self):
        a = td.sample(); d = a["debts"][0]
        d.update(aggregate=True, creditor=None, reason="Debiti bancari comunicati solo in aggregato")
        self.assertFalse(has(v_debt(a), "aggregate"))
        d["creditor"] = "Banca demo A"
        self.assertTrue(has(v_debt(a), "non ha un unico creditore"))


class Sources(unittest.TestCase):
    def test_decision_needs_dated_act(self):
        errs = []
        common.source_ok({"ref": "Delibera CdA"}, "DECISIONE_APPROVATA", "ASM-01", errs)
        self.assertTrue(has(errs, "DECISIONE_APPROVATA richiede ref e date ISO"))
        errs = []
        common.source_ok({"ref": "Delibera CdA", "date": "2026-11-20"}, "DECISIONE_APPROVATA", "ASM-01", errs)
        self.assertEqual(errs, [])

    def test_conflict_needs_two_sources(self):
        errs = []
        common.conflict_ok({"sources": [{"ref": "Bilancio", "date": "2026-01-10"}]}, "REC-01", errs)
        self.assertTrue(has(errs, "una differenza dentro un'unica fonte è DA_CONFERMARE"))


class LocalVocabulary(unittest.TestCase):
    def test_vocabulary_copied_and_linked(self):
        voc = (ROOT / "references" / "status-vocabulary.md").read_text(encoding="utf-8")
        for st in common.STATUSES + common.OUTCOMES:
            self.assertIn(st, voc)
        for skill in ROOT.glob("financial-*/SKILL.md"):
            text = skill.read_text(encoding="utf-8")
            self.assertIn("../references/status-vocabulary.md", text, skill.parent.name)
            self.assertNotIn("github.com/aigconsulting/skills-core", text, skill.parent.name)


if __name__ == "__main__":
    unittest.main()
