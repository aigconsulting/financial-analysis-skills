"""Niente dati dedotti: contesto, valute e unità, date come scritte (as_written), uguali in tutte le skill."""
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


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def first_with(node, key):
    if isinstance(node, dict):
        if key in node and node is not None and not isinstance(node.get(key), (dict, list)) and "id" in node:
            return node
        for v in node.values():
            r = first_with(v, key)
            if r is not None:
                return r
    elif isinstance(node, list):
        for v in node:
            r = first_with(v, key)
            if r is not None:
                return r
    return None


class NoDeduction(unittest.TestCase):
    def test_disguised_placeholders_in_context(self):
        for name, (validate, path) in SKILLS.items():
            with self.subTest(skill=name):
                d = load(path); d["context"]["subject"] = "Holding (denominazione non indicata nel messaggio)"
                self.assertTrue(any("descrive un dato ignoto" in e for e in validate(d)))
                d = load(path); d["context"]["perimeter"] = "non dichiarato (individuale o consolidato da confermare)"
                self.assertTrue(any("descrive un dato ignoto" in e for e in validate(d)))

    def test_currency_and_unit_fields_reject_phrases(self):
        for name, (validate, path) in SKILLS.items():
            with self.subTest(skill=name):
                d = load(path); d["context"]["currency"] = "valuta non indicata"
                self.assertTrue(any("non ammessa" in e for e in validate(d)))
                d = load(path); rec = first_with(d, "unit") or first_with(d, "currency")
                key = "unit" if "unit" in rec else "currency"
                rec[key] = "n.d." if key == "unit" else "valuta non indicata"
                self.assertTrue(validate(d))

    def test_as_written_keeps_relative_periods(self):
        for name, (validate, path) in SKILLS.items():
            with self.subTest(skill=name):
                d = load(path); d["context"]["as_written"] = "prossimi tre mesi"
                self.assertEqual(validate(d), [])
                d["context"]["as_written"] = " "
                self.assertTrue(validate(d))
