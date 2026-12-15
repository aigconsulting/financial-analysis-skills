import unittest

from scripts import common


class Sources(unittest.TestCase):
    def errs(self, src, status, as_of="2026-03-01", reason_ok=True):
        e = []
        common.source_ok(src, status, "X-01", e, as_of, reason_ok)
        return e

    def test_verified_needs_examined_dated_document_not_after_as_of(self):
        self.assertEqual(self.errs({"ref": "Bilancio", "date": "2026-02-20", "examined": True}, "VERIFICATO"), [])
        self.assertTrue(self.errs({"ref": "Bilancio", "date": "2026-02-20", "examined": False}, "VERIFICATO"))
        self.assertTrue(self.errs({"ref": "Bilancio", "date": None, "examined": True}, "VERIFICATO"))
        late = self.errs({"ref": "Scadenziario", "date": "2026-12-31", "examined": True}, "VERIFICATO")
        self.assertTrue(any("dopo la data di riferimento" in x for x in late))

    def test_declared_cited_document_without_date_needs_reason(self):
        cited = {"ref": "Estratto conto citato nel messaggio del 2026-03-01, non fornito", "date": None, "examined": False}
        self.assertEqual(self.errs(cited, "DICHIARATO"), [])
        self.assertTrue(any("motivo richiesto" in x for x in self.errs(cited, "DICHIARATO", reason_ok=False)))
        self.assertTrue(self.errs({"ref": ""}, "DICHIARATO"))
        self.assertTrue(any("examined" in x for x in self.errs({"ref": "m", "date": None, "examined": "no"}, "DICHIARATO")))

    def test_approved_decision_needs_dated_act(self):
        self.assertTrue(self.errs({"ref": "Delibera"}, "DECISIONE_APPROVATA"))
        self.assertEqual(self.errs({"ref": "Delibera del CdA", "date": "2026-02-01"}, "DECISIONE_APPROVATA"), [])

    def test_conflict_needs_two_distinct_sources(self):
        e = []
        common.conflict_ok({"sources": [{"ref": "Bilancio", "date": "2026-01-01"}]}, "X", e)
        self.assertTrue(e)
        e = []
        common.conflict_ok({"sources": [{"ref": "A", "date": "2026-01-01", "amount": 1}, {"ref": "B", "date": "2026-01-01", "amount": 2}]}, "X", e)
        self.assertEqual(e, [])
        common.conflict_ok({"sources": [{"ref": "A", "date": "2026-01-01", "amount": 1}, {"ref": "B", "date": "2026-01-01", "amount": 1}]}, "X", e)
        self.assertTrue(any("coincidono" in x for x in e))

    def test_period_end(self):
        self.assertEqual(common.period_end("2026"), "2026-12-31")
        self.assertEqual(common.period_end("2024-02"), "2024-02-29")
        self.assertIsNone(common.period_end("2026 e 2027"))


if __name__ == "__main__":
    unittest.main()
