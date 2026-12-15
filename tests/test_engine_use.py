"""Tema 7: i validatori ricalcolano con le operazioni del motore (scripts/indicators.py), non con aritmetica propria."""
import unittest

from scripts import indicators
from scripts import validate_analysis, validate_bizplan, validate_cash, validate_debt, validate_performance

USES = {
    validate_analysis: ("ratio", "days", "delta", "total", "signed_sum"),
    validate_debt: ("ratio", "sum_same_currency"),
    validate_cash: ("total", "net_position"),
    validate_bizplan: ("product", "signed_sum"),
    validate_performance: ("ratio", "days", "average", "delta"),
}


class EngineUse(unittest.TestCase):
    def test_validators_import_engine_operations(self):
        for mod, names in USES.items():
            for n in names:
                self.assertIs(getattr(mod, n), getattr(indicators, n), f"{mod.__name__}.{n}")

    def test_skills_name_engine_operations(self):
        import pathlib
        root = pathlib.Path(__file__).resolve().parents[1]
        skills = {"financial-statement-analyzer": USES[validate_analysis], "financial-debt-sustainability": USES[validate_debt],
                  "financial-cash-management": USES[validate_cash], "financial-business-plan-designer": USES[validate_bizplan],
                  "financial-performance-reviewer": USES[validate_performance]}
        for skill, names in skills.items():
            text = (root / skill / "SKILL.md").read_text(encoding="utf-8")
            for n in names:
                self.assertIn(f"`{n}`", text, f"{skill}: operazione {n} non nominata")

    def test_engine_rejects_mixed_currency_and_partial_average(self):
        with self.assertRaises(ValueError):
            indicators.sum_same_currency([(1, "EUR"), (2, "USD")])
        with self.assertRaises(ValueError):
            indicators.average(100, None)
        self.assertEqual(indicators.net_position(100, 50, 30), 120)


if __name__ == "__main__":
    unittest.main()
