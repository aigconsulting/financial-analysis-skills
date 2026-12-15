"""Tema 5: i validatori non accettano più combinazioni incoerenti."""
import unittest

from scripts import common
from tests import test_validate_analysis as ta
from tests import test_validate_bizplan as tb
from tests import test_validate_cash as tc
from tests import test_validate_debt as td
from tests import test_validate_performance as tp
from scripts.validate_analysis import validate as v_analysis
from scripts.validate_bizplan import validate as v_bizplan
from scripts.validate_cash import validate as v_cash
from scripts.validate_debt import validate as v_debt
from scripts.validate_performance import validate as v_perf


def has(errs, fragment):
    return any(fragment in e for e in errs)


class NonApplicabileVsMancante(unittest.TestCase):
    def test_statement_non_positive_denominator_requires_non_applicabile(self):
        a = ta.sample(); i = ta.ind(a, "IND-01"); i["inputs"]["denominator"] = 0
        i.update(value=None, status="MANCANTE", reason="patrimonio netto non positivo")
        self.assertTrue(has(v_analysis(a), "richiesti stato NON_APPLICABILE"))
        i["status"] = "NON_APPLICABILE"
        self.assertEqual(v_analysis(a), [])

    def test_debt_non_positive_denominator_requires_non_applicabile(self):
        a = td.sample(); i = td.ind(a, "IND-01"); i["inputs"]["denominator"] = 0
        i.update(value=None, status="MANCANTE", reason="servizio del debito nullo", source=None)
        self.assertTrue(has(v_debt(a), "richiesti stato NON_APPLICABILE"))
        i["status"] = "NON_APPLICABILE"
        self.assertEqual(v_debt(a), [])

    def test_performance_engine_na_vs_missing(self):
        a = tp.complete(); tp.by(a, "inputs", "INP-02")["value"] = 0
        x = tp.by(a, "indicators", "IND-01"); x.update(value=None, status="MANCANTE", reason="patrimonio netto medio nullo")
        self.assertTrue(has(v_perf(a), "richiesti stato NON_APPLICABILE"))
        a = tp.sample(); x = tp.by(a, "indicators", "IND-04"); x["status"] = "NON_APPLICABILE"
        self.assertTrue(has(v_perf(a), "richiesti stato MANCANTE"))

    def test_statement_amount_status_consistent_with_value(self):
        a = ta.sample()
        amounts = [i for i in a["indicators"] if i.get("kind") == "amount" and i.get("value") is not None]
        if not amounts:
            self.skipTest("esempio senza importi")
        amounts[0]["status"] = "MANCANTE"; amounts[0]["reason"] = "x"
        self.assertTrue(has(v_analysis(a), "importo presente ma stato MANCANTE"))


class NullCurrencyPerformance(unittest.TestCase):
    def doc(self):
        a = tp.complete(); a["context"]["currency"] = None
        for i in a["inputs"]:
            i["currency"] = None
        a["outcome"] = "PARZIALE"; a["outcome_reason"] = "Valuta non indicata"
        return a

    def test_same_source_null_currency_capped_and_gap_required(self):
        a = self.doc()
        errs = v_perf(a)
        self.assertTrue(has(errs, "serve una lacuna EVD aperta"))
        self.assertTrue(has(errs, "con valuta ignota al più DICHIARATO"))

    def test_declared_currency_with_null_context_not_computed(self):
        a = self.doc(); tp.by(a, "inputs", "INP-01")["currency"] = "EUR"
        self.assertTrue(has(v_perf(a), "valuta del contesto null: input non omogenei"))


class PeriodNotConcluded(unittest.TestCase):
    def test_period_end(self):
        self.assertEqual(common.period_end("2026"), "2026-12-31")
        self.assertEqual(common.period_end("2026-02"), "2026-02-28")
        self.assertEqual(common.period_end("2024-02"), "2024-02-29")

    def test_performance_year_in_progress_is_forecast(self):
        a = tp.complete(); a["context"]["as_of"] = "2025-06-30"
        for x in a["inputs"]:
            if x["source"]:
                x["source"]["date"] = "2025-06-01"
        self.assertTrue(has(v_perf(a), "non è concluso alla data di riferimento"))

    def test_bizplan_year_in_progress_is_forecast(self):
        a = tb.complete(); a["context"]["as_of"] = "2025-06-30"
        self.assertTrue(has(v_bizplan(a), "non è concluso alla data di riferimento"))


class PartialPositionCash(unittest.TestCase):
    def test_partials_rejected(self):
        a = tc.sample(); p = tc.by(a, "positions", "POS-02"); p["opening"] = 1000
        self.assertTrue(has(v_cash(a), "nessun parziale"))


if __name__ == "__main__":
    unittest.main()
