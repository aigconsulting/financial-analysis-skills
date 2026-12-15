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
        a = sample(); ind(a, "IND-01")["numerator_basis"] = "EBIT"
        self.bad(a, "numerator_basis CFADS")

    def test_ebitda_needs_reconciliation(self):
        a = sample(); ind(a, "IND-03")["reconciliation_id"] = None
        self.bad(a, "EBITDA solo con reconciliation_id")

    def test_leverage_on_ebitda_needs_reconciliation(self):
        a = sample(); ind(a, "IND-04")["reconciliation_id"] = "REC-99"
        self.bad(a, "EBITDA solo con reconciliation_id")

    def test_verified_needs_examined_dated_source(self):
        a = sample(); ind(a, "IND-02")["source"]["examined"] = False
        self.bad(a, "esaminato e datato")
        a = sample(); ind(a, "IND-02")["source"]["date"] = "n.d."
        self.bad(a, "esaminato e datato")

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

    # --- correzioni dopo la prova con agente (eval-results.md) ---
    def complete(self):
        """Scheda COMPLETO ammessa: perimetro noto, debiti VERIFICATO, nessun covenant né lacuna aperta."""
        a = sample()
        a["outcome"] = "COMPLETO"; a.pop("outcome_reason")
        d = a["debts"][0]
        d["status"] = "VERIFICATO"; d["source"]["examined"] = True
        a["debts"] = [d]
        a["covenants"] = []
        a["gaps"] = []
        a["reconciliations"][0]["status"] = "VERIFICATO"; a["reconciliations"][0]["source"]["examined"] = True
        a["indicators"] = [i for i in a["indicators"] if i["id"] != "IND-04"]
        for i in a["indicators"]:
            i["status"] = "VERIFICATO"; i["source"]["examined"] = True
        return a

    def test_complete_base_is_valid(self):
        self.assertEqual(validate(self.complete()), [])

    def test_false_positive_ebitda_word_in_label(self):
        # il DSCR dice nell'etichetta che il CFADS non è ricavabile dall'EBITDA: nessun errore
        a = sample(); i = ind(a, "IND-01")
        i["inputs_labels"]["numerator"] = "CFADS dichiarato (non ricavabile dall'EBITDA)"
        i.pop("reconciliation_id", None)
        self.assertEqual(validate(a), [])
        i["inputs_labels"]["denominator"] = "servizio del debito, non EBITDA"
        self.assertEqual(validate(a), [])

    def test_true_case_ebitda_as_dscr_numerator_rejected(self):
        a = sample(); ind(a, "IND-01")["numerator_basis"] = "EBITDA"
        self.bad(a, "numerator_basis CFADS")

    def test_true_case_ebitda_basis_without_reconciliation_rejected(self):
        a = sample(); i = ind(a, "IND-02"); i["numerator_basis"] = "EBITDA"; i["status"] = "DICHIARATO"
        i["source"]["examined"] = False
        self.bad(a, "EBITDA solo con reconciliation_id")
        i["reconciliation_id"] = "REC-01"
        self.assertEqual(validate(a), [])
        a = sample(); ind(a, "IND-04")["reconciliation_id"] = None
        self.bad(a, "EBITDA solo con reconciliation_id")

    def test_basis_required_and_in_vocabulary(self):
        a = sample(); del ind(a, "IND-01")["numerator_basis"]
        self.bad(a, "numerator_basis: tipo strutturato")
        a = sample(); ind(a, "IND-01")["denominator_basis"] = "boh"
        self.bad(a, "denominator_basis: tipo strutturato")

    def test_ebitda_declared_with_missing_reconciliation_record(self):
        a = sample(); r = a["reconciliations"][0]
        r["status"] = "MANCANTE"; r["source"] = None; r["note"] = "Voci non fornite"
        self.assertEqual(validate(a), [])
        ind(a, "IND-03")["reconciliation_id"] = "REC-09"
        self.bad(a, "EBITDA solo con reconciliation_id")

    def test_declared_value_allowed_never_in_value(self):
        a = sample(); i = ind(a, "IND-01")
        i["inputs"] = {"numerator": None, "denominator": None}; i["value"] = None
        i["status"] = "MANCANTE"; i["reason"] = "CFADS e servizio del debito non forniti"; i["source"] = None
        i["declared_value"] = {"value": 1.35, "status": "DICHIARATO",
                               "source": {"ref": "Messaggio utente del 2026-12-10 (da commercialista)", "date": "2026-12-10", "examined": False}}
        self.assertEqual(validate(a), [])
        i["value"] = 1.35
        self.bad(a, "il valore deve essere null")

    def test_declared_value_not_verified_and_needs_ref(self):
        a = sample(); i = ind(a, "IND-01")
        i["declared_value"] = {"value": 1.35, "status": "VERIFICATO", "source": {"ref": "x", "date": "2026-12-10", "examined": False}}
        self.bad(a, "solo DICHIARATO")
        i["declared_value"] = {"value": 1.35, "status": "DICHIARATO", "source": None}
        self.bad(a, "riferimento (messaggio/data) richiesto")
        i["declared_value"] = {"value": 1.35, "status": "DICHIARATO", "source": {"ref": "x", "date": "2026-12-10", "examined": True}}
        self.bad(a, "deve essere false")
        i["declared_value"] = {"value": "1,35", "status": "DICHIARATO", "source": {"ref": "x"}}
        self.bad(a, "declared_value")

    def test_debt_currency_required(self):
        a = sample(); del a["debts"][0]["currency"]
        self.bad(a, "currency: richiesta")

    def test_debt_other_currency_recorded_not_summed(self):
        a = sample(); d = a["debts"][0]
        d["currency"] = "USD"; d["reason"] = "Valuta diversa dal contesto EUR: nessun cambio fornito, non sommato né confrontato"
        self.assertEqual(validate(a), [])
        d["reason"] = None
        self.bad(a, "valuta diversa dal contesto")

    def test_complete_rejected_with_foreign_currency(self):
        a = self.complete(); a["debts"][0]["currency"] = "USD"; a["debts"][0]["reason"] = "cambio non fornito"
        self.bad(a, "valuta non omogenea")

    def test_indicative_amount_allowed_as_declared_or_hypothesis(self):
        a = sample(); d = a["debts"][1]
        d["outstanding"] = 250000; d["indicative"] = ["outstanding"]; d["status"] = "DICHIARATO"
        d["reason"] = "Importo 'circa' dato a voce, tasso non fornito"
        d["source"] = {"ref": "Messaggio utente del 2026-12-10", "date": "2026-12-10", "examined": False}
        self.assertEqual(validate(a), [])
        d["status"] = "IPOTESI"; d["source"] = None
        self.assertEqual(validate(a), [])

    def test_indicative_amount_still_rejected_when_verified_or_null(self):
        a = sample(); d = a["debts"][1]
        d["outstanding"] = 250000; d["indicative"] = ["outstanding"]; d["status"] = "VERIFICATO"
        d["source"] = {"ref": "x", "date": "2026-12-10", "examined": True}
        self.bad(a, "valore indicativo registrabile solo con stato")
        d["status"] = "DICHIARATO"; d["outstanding"] = None; d["source"] = {"ref": "x"}
        self.bad(a, "indicative: elenco di campi valorizzati")
        d["indicative"] = []
        self.bad(a, "indicative: elenco di campi valorizzati")

    def test_indicative_does_not_relax_missing_without_flag(self):
        a = sample(); d = a["debts"][1]
        d["status"] = "DICHIARATO"; d["source"] = {"ref": "x"}
        self.bad(a, "stati ammessi: MANCANTE")

    def test_complete_rejected_with_indicative_amount(self):
        a = self.complete(); d = a["debts"][0]; d["indicative"] = ["outstanding"]; d["status"] = "DICHIARATO"
        self.bad(a, "importi indicativi")

    def test_complete_rejected_with_pending_covenant(self):
        a = self.complete(); a["covenants"] = sample()["covenants"]
        self.bad(a, "covenant non confermato")
        c = a["covenants"][0]; c["status"] = "DICHIARATO"; c["source"] = {"ref": "Contratto riferito dall'utente"}
        self.bad(a, "limite contrattuale richiesto")
        c["contract_limit"] = 1.1; c["reason"] = None
        self.bad(a, "COV-01 in stato DICHIARATO")  # covenant solo riferito: non esaminato
        c["status"] = "VERIFICATO"; c["source"] = {"ref": "Contratto demo, art. 9", "date": "2026-02-20", "examined": True}
        self.assertEqual(validate(a), [])

    def test_complete_rejected_with_unexamined_or_missing_schedule(self):
        a = self.complete(); a["debts"][0]["status"] = "DICHIARATO"; a["debts"][0]["source"]["examined"] = False
        self.bad(a, "scadenziario esaminato")
        a = self.complete(); a["debts"] = []
        self.bad(a, "nessun debito registrato")
        a = self.complete(); a["debts"] = sample()["debts"]
        self.bad(a, "scadenziario esaminato")

    def test_complete_rejected_with_open_gap_or_reconciliation(self):
        a = self.complete(); a["gaps"] = [{"id": "GAP-01", "item": "covenant da confermare", "closing_data": "contratto", "status": "DA_CONFERMARE"}]
        self.bad(a, "lacune aperte")
        a = self.complete(); a["reconciliations"][0]["status"] = "MANCANTE"; a["reconciliations"][0]["source"] = None
        self.bad(a, "riconciliazione non confermata")

    # --- seconda prova: null ammesso dove l'utente può non fornire il dato, segnaposti sempre rifiutati
    def test_creditor_null_allowed_with_reason_placeholder_rejected(self):
        a = sample(); a["debts"][0]["creditor"] = None
        self.bad(a, "creditore null, motivo richiesto")
        a["debts"][0]["reason"] = "Creditore non indicato dall'utente"
        self.assertEqual(validate(a), [])
        a["debts"][0]["creditor"] = "non indicato"
        self.bad(a, "segnaposto")
        a["debts"][0]["creditor"] = ""
        self.bad(a, "creditor")
        del a["debts"][0]["creditor"]
        self.bad(a, "creditor")

    def test_context_fields_null_allowed_placeholder_and_missing_rejected(self):
        for f in ("subject", "currency", "period"):
            a = sample(); a["context"][f] = None
            if f == "currency":  # con valuta ignota: strumenti con motivo, unità non dedotta
                for d in a["debts"]:
                    d["reason"] = d["reason"] or "Valuta del contesto non indicata"
                ind(a, "IND-03")["unit"] = "importo, valuta non dichiarata"
                self.bad(a, "unità 'importo, valuta non dichiarata' non ammessa")
                ind(a, "IND-03")["unit"] = None; ind(a, "IND-03")["reason"] = "Valuta non dichiarata dall'utente"
            self.assertEqual(validate(a), [], f)
            for ph in ("non indicato", "non indicata", "n.d.", "ignoto"):
                a["context"][f] = ph
                self.bad(a, "segnaposto")
            a["context"][f] = ""
            self.bad(a, f"context.{f}")
            del a["context"][f]
            self.bad(a, f"context.{f}")

    def test_complete_rejected_with_null_context_or_creditor(self):
        self.assertEqual(validate(self.complete()), [])
        for f in ("subject", "currency", "period"):
            a = self.complete(); a["context"][f] = None
            self.bad(a, "contesto incompleto")
        a = self.complete(); a["debts"][0]["creditor"] = None; a["debts"][0]["reason"] = "x"
        self.bad(a, "creditore non indicato")

    def test_unknown_context_currency_blocks_deduced_unit(self):
        a = sample(); a["context"]["currency"] = None
        self.bad(a, "non si deduce")  # EBITDA in EUR con valuta del contesto ignota
        ind(a, "IND-03")["unit"] = "importo, valuta non dichiarata"
        errs = validate(a)
        self.assertFalse(any("non si deduce" in e for e in errs), errs)

    def test_indicator_period_null_needs_reason_placeholder_rejected(self):
        a = sample(); i = ind(a, "IND-01"); i["period"] = None
        self.bad(a, "periodo null, motivo richiesto")
        i["reason"] = "Periodo non indicato dall'utente"
        self.assertEqual(validate(a), [])
        i["period"] = "non indicato"
        self.bad(a, "segnaposto")

    def test_term_years_separate_from_maturity(self):
        a = sample(); d = a["debts"][1]
        d["term_years"] = 10
        self.assertEqual(validate(a), [])
        d["maturity"] = 10
        self.bad(a, "data ISO")
        d["maturity"] = None; d["term_years"] = "10 anni"
        self.bad(a, "term_years")
        d["term_years"] = 0
        self.bad(a, "term_years")
        d["term_years"] = None
        self.assertEqual(validate(a), [])

    def test_term_years_indicative_and_maturity_null_needs_missing_status(self):
        a = sample(); d = a["debts"][0]
        d["maturity"] = None; d["term_years"] = 10
        self.bad(a, "dati mancanti (null)")
        d["status"] = "MANCANTE"; d["reason"] = "Data di inizio non fornita: scadenza non determinabile"
        self.assertEqual(validate(a), [])
        d["indicative"] = ["term_years"]; d["status"] = "DICHIARATO"
        self.assertEqual(validate(a), [])
        d["indicative"] = ["term_years"]; d["term_years"] = None
        self.bad(a, "indicative")

    def test_partial_debt_missing_fields_stay_null_not_zero(self):
        a = sample(); d = a["debts"][1]
        d["outstanding"] = None; d["rate"] = None
        self.assertEqual(validate(a), [])  # MANCANTE con motivo
        d["status"] = "DICHIARATO"
        self.bad(a, "dati mancanti (null)")

    def test_blocked_by_data_rejected_when_a_ratio_is_computed(self):
        a = sample(); a["outcome"] = "BLOCCATO_DA_DATI"; a["outcome_reason"] = "x"
        self.bad(a, "BLOCCATO_DA_DATI incompatibile con risultati calcolati")
        for i in a["indicators"]:
            if i["kind"] == "ratio":
                i["inputs"]["numerator"] = None; i["value"] = None; i["status"] = "MANCANTE"; i["reason"] = "dato mancante"; i["source"] = None
        self.assertEqual(validate(a), [])

    def test_cli_runs_from_repo_root(self):
        r = subprocess.run([sys.executable, "scripts/validate_debt.py", str(EXAMPLE.relative_to(ROOT))],
                           capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
