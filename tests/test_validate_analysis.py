import copy
import json
import pathlib
import unittest

from scripts.validate_analysis import validate

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "financial-statement-analyzer" / "references" / "example-analysis.json"


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def ind(doc, iid):
    return next(i for i in doc["indicators"] if i["id"] == iid)


class ValidateAnalysis(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_passes(self):
        self.assertEqual(validate(sample()), [])

    def test_value_must_match_recomputation(self):
        a = sample(); ind(a, "IND-01")["value"] = 0.2
        self.bad(a, "diverso dal valore ricalcolato")

    def test_days_recomputed(self):
        a = sample(); ind(a, "IND-03")["value"] = 60
        self.bad(a, "diverso dal valore ricalcolato")

    def test_non_positive_denominator_is_not_computable(self):
        a = sample(); i = ind(a, "IND-01"); i["inputs"]["denominator"] = 0
        self.bad(a, "denominatore non positivo")
        i["value"] = None; i["status"] = "NON_APPLICABILE"; i["reason"] = "patrimonio netto non positivo"
        self.assertEqual(validate(a), [])

    def test_missing_input_is_null_not_zero(self):
        a = sample(); i = ind(a, "IND-05"); i["value"] = 0
        self.bad(a, "deve essere null (non 0)")
        i["value"] = None; i["status"] = "VERIFICATO"
        self.bad(a, "richiesti status MANCANTE")

    def test_ebitda_needs_reconciliation(self):
        a = sample(); ind(a, "IND-04")["reconciliation_id"] = None
        self.bad(a, "EBITDA solo con reconciliation_id")

    def test_verified_ebitda_needs_verified_reconciliation(self):
        a = sample(); ind(a, "IND-04")["status"] = "VERIFICATO"
        self.bad(a, "riconciliazione REC-02 non VERIFICATO")

    def test_dscr_numerator_must_be_cfads(self):
        a = sample(); ind(a, "IND-05")["numerator_basis"] = "EBITDA"
        self.bad(a, "numerator_basis CFADS")
        a = sample(); del ind(a, "IND-05")["numerator_basis"]
        self.bad(a, "numerator_basis CFADS")

    def test_label_may_name_ebitda_to_exclude_it(self):
        # falso positivo della prova cieca (statement 04): l'etichetta cita l'EBITDA per escluderlo
        a = sample(); ind(a, "IND-05")["inputs_labels"]["numerator"] = "CFADS (non fornito; l'EBITDA 610.000 non è utilizzabile come CFADS)"
        self.assertEqual(validate(a), [])

    def test_ebitda_basis_needs_reconciliation(self):
        a = sample(); i = ind(a, "IND-02"); i["denominator_basis"] = "EBITDA"
        self.bad(a, "EBITDA solo con reconciliation_id")
        i["denominator_basis"] = "BOH"
        self.bad(a, "tipo strutturato")

    def test_balance_sheet_must_balance(self):
        a = sample(); a["reconciliations"][0]["assets"] = 1100000
        self.bad(a, "diverso da passivo")
        a["reconciliations"][0]["status"] = "DA_CONFERMARE"; a["reconciliations"][0]["note"] = "Differenza di 100000 da indagare"
        self.assertEqual(validate(a), [])
        # CONFLITTO_FONTI solo con due fonti distinte: una quadratura che non chiude in un'unica fonte è DA_CONFERMARE
        a["reconciliations"][0]["status"] = "CONFLITTO_FONTI"
        self.bad(a, "almeno due fonti documentali distinte")

    def test_no_thresholds_or_ratings(self):
        for key in ("soglia", "threshold", "rating", "giudizio_creditizio"):
            a = sample(); ind(a, "IND-01")[key] = "buono"
            self.bad(a, "campo non ammesso")

    def test_verified_needs_dated_source(self):
        a = sample(); ind(a, "IND-01")["source"]["date"] = "n.d."
        self.bad(a, "esaminato e datato")
        a = sample(); ind(a, "IND-01")["source"]["examined"] = False
        self.bad(a, "esaminato e datato")
        a = sample(); ind(a, "IND-01")["source"]["date"] = "2026-03-02"  # dopo as_of
        self.bad(a, "dopo la data di riferimento")

    def test_value_without_inputs_must_be_declared(self):
        a = sample(); i = ind(a, "IND-02"); i["inputs"] = None; i["status"] = "VERIFICATO"
        self.bad(a, "va in declared_value")
        i["declared_value"] = {"value": i.pop("value"), "status": "VERIFICATO",
                               "source": {"ref": "Messaggio utente demo del 2026-03-01", "date": "2026-03-01", "examined": False}}
        i["value"] = None; i["status"] = "DICHIARATO"; i["reason"] = "Valore riportato dal commercialista, input non forniti"
        self.bad(a, "declared_value.status: solo DICHIARATO")
        i["declared_value"]["status"] = "DICHIARATO"
        self.assertEqual([e for e in validate(a) if e.startswith("IND-02")], [])

    def test_context_and_outcome(self):
        a = sample(); a["context"]["currency"] = ""
        self.bad(a, "context.currency")
        # valori dedotti o segnaposti rifiutati, null ammesso (esclude COMPLETO)
        for f, bad in (("currency", "non omogenea: CHF (2025), EUR (2026)"), ("perimeter", "non dichiarato (individuale o consolidato da confermare)"),
                       ("subject", "Holding (denominazione non indicata nel messaggio)"), ("period", "n.d.")):
            a = sample(); a["context"][f] = bad
            self.assertTrue(validate(a), f)
            a["context"][f] = None
            if f == "currency":
                ind(a, "IND-04")["unit"] = None; ind(a, "IND-04")["reason"] = "Valuta non dichiarata"
            self.assertEqual(validate(a), [], f)
            a["outcome"] = "COMPLETO"
            self.bad(a, "contesto incompleto")
        a = sample(); a.pop("outcome_reason")
        self.bad(a, "outcome_reason")

    def test_status_outside_vocabulary(self):
        a = sample(); ind(a, "IND-01")["status"] = "STATO_INESISTENTE"
        self.bad(a, "fuori dal vocabolario")


if __name__ == "__main__":
    unittest.main()
