"""Tema 6: campi minimi per i dati dell'utente (nessun campo per giudizi)."""
import copy
import unittest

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

DOC = {"ref": "Bilancio 2025 demo (dato sintetico)", "date": "2026-02-20", "examined": True}
MSG = {"ref": "Messaggio utente demo del 2026-03-01", "date": "2026-03-01", "examined": False}


def has(errs, fragment):
    return any(fragment in e for e in errs)


def rec(doc, rid):
    return next(r for r in doc["reconciliations"] if r["id"] == rid)


class Statement(unittest.TestCase):
    def test_liabilities_plus_equity_aggregate(self):
        a = ta.sample(); r = rec(a, "REC-01")
        r.update(liabilities=None, equity=None, liabilities_plus_equity=950000, difference=50000,
                 status="DA_CONFERMARE", note="Totale passivo + PN dato in aggregato; differenza di 50.000 nell'unica fonte")
        self.assertEqual(v_analysis(a), [])
        r["difference"] = 40000
        self.assertTrue(has(v_analysis(a), "diverso dalla differenza ricalcolata"))
        r.update(liabilities=620000, equity=380000, difference=None)
        self.assertTrue(has(v_analysis(a), "diverso da passivo + patrimonio netto"))

    def test_difference_not_deduced_without_data(self):
        a = ta.sample(); r = rec(a, "REC-02"); r["difference"] = 0
        self.assertTrue(has(v_analysis(a), "nessuna differenza dedotta"))

    def test_components_signed_sum(self):
        a = ta.sample(); r = rec(a, "REC-02")
        comp = lambda label, sign, amount: {"label": label, "sign": sign, "amount": amount, "status": "DICHIARATO",
                                            "reason": None, "source": dict(MSG)}
        r["components"] = [comp("risultato operativo", 1, 300000), comp("ammortamenti", 1, 80000), comp("svalutazioni", 1, 20000)]
        r["total"] = 400000
        self.assertEqual(v_analysis(a), [])
        r["total"] = 390000
        self.assertTrue(has(v_analysis(a), "motore: signed_sum"))
        r["components"][2].update(amount=None, status="MANCANTE", reason="svalutazioni non fornite")
        self.assertTrue(has(v_analysis(a), "il totale deve essere null"))
        r["total"] = None
        self.assertEqual(v_analysis(a), [])

    def test_adjustments(self):
        a = ta.sample()
        a["adjustments"] = [{"id": "ADJ-01", "nature": "plusvalenza da cessione immobile", "description": "Componente non ricorrente dichiarata",
                             "amount": 120000, "currency": "EUR", "tax_effect": None, "status": "DICHIARATO",
                             "reason": "Effetto fiscale non indicato", "source": dict(MSG)}]
        self.assertEqual(v_analysis(a), [])
        a["adjustments"][0]["amount"] = None
        self.assertTrue(has(v_analysis(a), "ADJ-01.amount: null"))
        a["adjustments"][0].update(amount=120000, tax_effect="circa 30%")
        self.assertTrue(has(v_analysis(a), "tax_effect"))


class Debt(unittest.TestCase):
    def test_maturity_period(self):
        a = td.sample(); d = a["debts"][0]; d.update(maturity=None, maturity_period="2031", as_written="fino al 2031")
        self.assertEqual(v_debt(a), [])
        d["maturity_period"] = "fino al 2031"
        self.assertTrue(has(v_debt(a), "maturity_period"))
        d.update(maturity="2028-06-30", maturity_period="2027-09")
        self.assertTrue(has(v_debt(a), "incoerente con maturity"))

    def test_planned_debts_always_ipotesi(self):
        a = td.sample()
        a["planned_debts"] = [{"id": "PDB-01", "description": "Nuovo mutuo ipotizzato dall'utente", "amount": 200000,
                               "currency": "EUR", "rate": None, "maturity_period": "2032", "status": "IPOTESI",
                               "reason": "Tasso non indicato", "source": dict(MSG)}]
        self.assertEqual(v_debt(a), [])
        a["planned_debts"][0]["status"] = "DICHIARATO"
        self.assertTrue(has(v_debt(a), "sempre IPOTESI"))

    def test_totals_same_currency(self):
        a = td.sample(); a["debts"][1].update(outstanding=150000, status="DICHIARATO", source=dict(MSG), reason=None)
        a["debts"][1].pop("indicative", None)
        errs_before = v_debt(a)
        a["totals"] = [{"id": "TOT-01", "label": "debito residuo", "debt_ids": ["DEB-01", "DEB-02"], "currency": "EUR",
                        "value": 450000, "status": "DICHIARATO", "reason": None}]
        self.assertEqual(v_debt(a), errs_before)
        a["totals"][0]["value"] = 400000
        self.assertTrue(has(v_debt(a), "motore: sum_same_currency"))
        a["debts"][1]["currency"] = "USD"; a["debts"][1]["reason"] = "Strumento in USD"
        self.assertTrue(has(v_debt(a), "valute diverse"))
        a["totals"][0].update(value=None, status="NON_VERIFICABILE", reason="Valute diverse senza cambio documentato")
        self.assertFalse(has(v_debt(a), "TOT-01"))


class Cash(unittest.TestCase):
    def test_balance_perimeter(self):
        a = tc.sample(); a["balances"][0]["perimeter"] = "conto della controllante"
        self.assertEqual(v_cash(a), [])
        a["balances"][0]["perimeter"] = ""
        self.assertTrue(has(v_cash(a), "perimeter"))

    def test_declared_absent_category(self):
        a = tc.sample()
        a["flows"].append({"id": "FLW-09", "direction": None, "category": "ALTRO", "description": "Nessun affitto (dichiarato)",
                           "period": "2026-01", "currency": "EUR", "amount": None, "due_date": None, "forecast": False,
                           "status": "NON_APPLICABILE", "reason": "L'utente dichiara di non pagare affitti",
                           "source": dict(MSG)})
        self.assertFalse(has(v_cash(a), "FLW-09"))
        a["flows"][-1]["status"] = "MANCANTE"
        self.assertTrue(has(v_cash(a), "FLW-09.direction"))


class Bizplan(unittest.TestCase):
    def test_new_categories(self):
        a = tb.complete()
        a["assumptions"].append(tb.asm(20, "ONERI_FINANZIARI", 3000, "EUR", src=tb.BUDGET))
        self.assertEqual(v_bizplan(a), [])
        b = tb.complete()
        b["assumptions"] = [x for x in b["assumptions"] if x["category"] not in ("RICAVI_VOLUMI",)]
        self.assertTrue(has(v_bizplan(b), "RICAVI_VOLUMI e RICAVI_PREZZI, oppure RICAVI_TOTALI"))

    def test_sources_amount_in_conflict(self):
        a = tb.sample()
        target = next(x for x in a["lines"] if x.get("value") is not None and x.get("forecast") is False)
        target.update(value=None, status="CONFLITTO_FONTI", reason="Due documenti riportano importi diversi", source=None,
                      sources=[{"ref": "Bilancio A", "date": "2026-01-10", "amount": 500000},
                               {"ref": "Situazione B", "date": "2026-01-20", "amount": "520.000"}])
        self.assertTrue(has(v_bizplan(a), "sources[1].amount"))

    def test_carried_cash(self):
        a = tb.complete()
        ci = next(x for x in a["lines"] if x["item"] == "CASSA_INIZIALE" and x["period"] == "2026")
        cf = next(x for x in a["lines"] if x["item"] == "CASSA_FINALE" and x["period"] == "2025")
        ci.update(forecast=False, status="VERIFICATO", source=dict(tb.DOC), assumption_ids=[], carried_from=cf["id"])
        self.assertEqual([e for e in v_bizplan(a) if ci["id"] in e], [])
        ci["value"] = cf["value"] + 1
        self.assertTrue(has(v_bizplan(a), "diverso dalla cassa finale riportata"))


class Performance(unittest.TestCase):
    def doc(self):
        a = tp.complete()
        a["inputs"] += [tp.inp(7, "PATRIMONIO_NETTO", "2024", 180000), tp.inp(8, "PATRIMONIO_NETTO", "2025", 204000)]
        pn = tp.by(a, "inputs", "INP-02"); pn["average_of"] = ["INP-07", "INP-08"]
        return a

    def test_average_from_two_balances(self):
        a = self.doc(); self.assertEqual(v_perf(a), [])
        tp.by(a, "inputs", "INP-02")["value"] = 200000
        self.assertTrue(has(v_perf(a), "motore: average"))

    def test_average_with_closing_only_is_missing(self):
        a = self.doc(); a["outcome"] = "PARZIALE"; a["outcome_reason"] = "PN di apertura mancante"
        tp.by(a, "inputs", "INP-07").update(value=None, status="MANCANTE", reason="PN 2024 non fornito")
        self.assertTrue(has(v_perf(a), "medio non calcolabile"))

    def test_context_period_range(self):
        a = tp.complete(); a["context"]["period"] = "2024/2025"
        self.assertEqual(v_perf(a), [])
        a["context"]["period"] = "2024-2025 circa"
        self.assertTrue(has(v_perf(a), "context.period"))

    def test_new_items(self):
        a = tp.complete(); a["inputs"].append(tp.inp(9, "IMPOSTE", "2025", 8000))
        a["inputs"].append(tp.inp(10, "RISULTATO_ANTE_IMPOSTE", "2025", 32000))
        self.assertEqual(v_perf(a), [])


if __name__ == "__main__":
    unittest.main()
