import copy
import json
import pathlib
import subprocess
import sys
import unittest

from scripts.validate_cash import validate, STATUSES, OUTCOMES

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "financial-cash-management" / "references" / "example-cash.json"
SRC = {"ref": "Estratto conto demo (dato sintetico)", "date": "2026-01-04", "examined": True}
SRC2 = {"ref": "Contratto fornitura demo (dato sintetico)", "date": "2026-01-03", "examined": True}
# estratto conto di gennaio che prova i movimenti (incasso e pagamento avvenuti)
SRC3 = {"ref": "Estratto conto gennaio demo (dato sintetico)", "date": "2026-02-01", "examined": True}


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def by(doc, key, iid):
    return next(i for i in doc[key] if i["id"] == iid)


def complete():
    """Scheda COMPLETO: tutto VERIFICATO, valuta del contesto, nessuna lacuna."""
    return {
        "context": {"subject": "Azienda demo SRL", "currency": "EUR", "period": "gennaio 2026",
                    "perimeter": "individuale", "horizon": {"start": "2026-01-01", "end": "2026-01-31"},
                    "as_of": "2026-02-02"},
        "outcome": "COMPLETO", "outcome_reason": None,
        "balances": [{"id": "CAS-01", "account": "Conto demo A", "currency": "EUR", "amount": 100000,
                      "balance_date": "2026-01-04", "status": "VERIFICATO", "reason": None, "source": dict(SRC)}],
        "flows": [
            {"id": "FLW-01", "direction": "incasso", "category": "CLIENTI", "description": "Fattura cliente",
             "period": "2026-01", "currency": "EUR", "amount": 30000, "due_date": "2026-01-20", "forecast": False,
             "settled": True, "status": "VERIFICATO", "reason": None, "source": dict(SRC3)},
            {"id": "FLW-02", "direction": "pagamento", "category": "FORNITORI", "description": "Fattura fornitore",
             "period": "2026-01", "currency": "EUR", "amount": 45000, "due_date": "2026-01-25", "forecast": False,
             "settled": True, "status": "VERIFICATO", "reason": None, "source": dict(SRC3)}],
        "positions": [{"id": "POS-01", "period": "2026-01", "currency": "EUR", "opening_balance_id": "CAS-01",
                       "opening_position_id": None, "flow_ids": ["FLW-01", "FLW-02"], "opening": 100000,
                       "inflows": 30000, "outflows": 45000, "closing": 85000, "status": "VERIFICATO", "reason": None}],
        "peak_need": {"value": 0, "status": "VERIFICATO", "reason": None},
        "reconciliations": [], "gaps": [],
    }


class ValidateCash(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_vocabulary(self):
        self.assertEqual(len(STATUSES), 10)
        self.assertEqual(len(OUTCOMES), 4)

    def test_example_passes(self):
        self.assertEqual(validate(sample()), [])

    def test_cli_on_example(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_cash.py"), str(EXAMPLE)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("PASS", r.stdout)

    def test_cli_fails_on_bad_file(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_cash.py"), str(ROOT / "nonesiste.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)

    # vocabolario
    def test_status_outside_vocabulary(self):
        a = sample(); by(a, "balances", "CAS-01")["status"] = "CONFERMATO"
        self.bad(a, "fuori dal vocabolario")

    def test_outcome_outside_vocabulary(self):
        a = sample(); a["outcome"] = "FALLITO"
        self.bad(a, "non valido; esiti ammessi")

    def test_outcome_other_than_complete_needs_reason(self):
        a = sample(); a["outcome_reason"] = None
        self.bad(a, "outcome_reason")
        a["outcome_reason"] = "Dati parziali"
        self.assertEqual(validate(a), [])

    # null-friendly, segnaposti
    def test_placeholder_rejected(self):
        for ph in ("n.d.", "non indicato", "TBD", "-", "ignoto", "unknown", "da definire"):
            a = sample(); a["context"]["subject"] = ph
            self.bad(a, "segnaposto")
        a = sample(); a["context"]["subject"] = None
        self.assertEqual(validate(a), [])

    def test_null_context_allowed_but_blocks_complete(self):
        a = complete(); a["context"]["period"] = None
        self.bad(a, "COMPLETO incompatibile con contesto incompleto")
        a["outcome"] = "PARZIALE"; a["outcome_reason"] = "periodo non indicato"
        self.assertEqual(validate(a), [])

    def test_null_horizon_blocks_complete(self):
        a = complete(); a["context"]["horizon"]["end"] = None
        self.bad(a, "COMPLETO incompatibile con contesto incompleto")
        a["context"]["horizon"] = {"start": "2026-01-01"}
        self.bad(a, "context.horizon")

    def test_unknown_perimeter_blocks_complete(self):
        a = complete(); a["context"]["perimeter"] = None
        self.bad(a, "perimetro ignoto")

    def test_missing_amount_not_zero(self):
        a = sample(); b = by(a, "balances", "CAS-02"); b["status"] = "DICHIARATO"
        self.bad(a, "dati mancanti (null)")

    def test_missing_requires_reason(self):
        a = sample(); by(a, "flows", "FLW-05")["reason"] = None
        self.bad(a, "motivo richiesto")

    def test_negative_flow_amount_rejected(self):
        a = sample(); by(a, "flows", "FLW-02")["amount"] = -60000
        self.bad(a, "non negativo")

    def test_negative_balance_allowed(self):
        a = complete(); a["balances"][0]["amount"] = -5000
        p = a["positions"][0]; p["opening"] = -5000; p["closing"] = -20000
        a["peak_need"]["value"] = 20000
        self.assertEqual(validate(a), [])

    # fonti
    def test_verified_needs_examined_dated_source(self):
        a = complete(); a["balances"][0]["source"]["examined"] = False
        self.bad(a, "VERIFICATO richiede")
        a = complete(); a["balances"][0]["source"]["date"] = None
        self.bad(a, "VERIFICATO richiede")
        self.assertEqual(validate(complete()), [])

    def test_declared_needs_reference(self):
        a = sample(); by(a, "balances", "CAS-01")["source"] = None
        self.bad(a, "DICHIARATO richiede il riferimento")

    def test_chat_declaration_is_never_verified(self):
        a = sample(); b = by(a, "balances", "CAS-01"); b["status"] = "VERIFICATO"
        self.bad(a, "VERIFICATO richiede")

    def test_conflict_needs_two_distinct_sources_and_null_amount(self):
        a = sample(); b = by(a, "balances", "CAS-02")
        b.update(status="CONFLITTO_FONTI", reason="Estratto conto e riconciliazione bancaria divergono",
                 sources=[dict(SRC), dict(SRC2)])
        self.assertEqual(validate(a), [])
        b["sources"] = [dict(SRC)]
        self.bad(a, "almeno due fonti documentali distinte")
        b["sources"] = [dict(SRC), dict(SRC)]
        self.bad(a, "almeno due fonti documentali distinte")
        b["sources"] = [dict(SRC), {"ref": "Chat", "date": None, "examined": False}]
        self.bad(a, "almeno due fonti documentali distinte")
        b["sources"] = [dict(SRC), dict(SRC2)]; b["amount"] = 1000
        self.bad(a, "importo null")

    def test_indicative_amount_not_in_calculation(self):
        a = sample(); f = by(a, "flows", "FLW-02"); f["indicative"] = ["amount"]
        self.bad(a, "flussi non utilizzabili nel calcolo")
        f["status"] = "VERIFICATO"
        self.bad(a, "indicativo registrabile solo con stato")

    def test_indicative_flow_with_null_position_allowed(self):
        a = sample(); f = by(a, "flows", "FLW-02"); f["indicative"] = ["amount"]
        p = by(a, "positions", "POS-01"); p.update(opening=None, inflows=None, outflows=None, closing=None)
        p["status"] = "MANCANTE"; p["reason"] = "Un pagamento è solo indicativo"
        p2 = by(a, "positions", "POS-02"); p2["opening"] = None
        self.assertEqual([e for e in validate(a) if "POS-01" in e], [])

    # posizione netta
    def test_closing_recomputed(self):
        a = sample(); by(a, "positions", "POS-01")["closing"] = 140000
        self.bad(a, "diverso dal valore ricalcolato")

    def test_closing_zero_not_accepted_for_missing_inputs(self):
        a = sample(); by(a, "positions", "POS-02")["closing"] = 0
        self.bad(a, "deve essere null (non 0)")

    def test_outflows_must_match_flows(self):
        a = sample(); by(a, "positions", "POS-01")["outflows"] = 60000
        self.bad(a, "diverso dalla somma dei flussi")

    def test_missing_flow_amount_forces_null_outflows(self):
        a = sample(); by(a, "positions", "POS-02")["outflows"] = 40000
        self.bad(a, "deve essere null")

    def test_no_zero_deduced_for_empty_group(self):
        a = complete(); p = a["positions"][0]; p["flow_ids"] = ["FLW-02"]; p["inflows"] = 0; p["closing"] = 55000
        self.bad(a, "nessuno zero dedotto")
        p.update(opening=None, inflows=None, outflows=None, closing=None); p["status"] = "MANCANTE"; p["reason"] = "incassi non indicati"
        self.assertEqual([e for e in validate(a) if "inflows" in e or "closing" in e], [])

    def test_different_currency_not_summed(self):
        a = complete(); a["flows"][1]["currency"] = "USD"; a["flows"][1]["reason"] = "valuta diversa, non omogenea"
        self.bad(a, "valuta non omogenea o ignota")
        self.bad(a, "outflows deve essere null")

    def test_different_currency_needs_reason(self):
        a = complete(); a["flows"][1]["currency"] = "USD"
        self.bad(a, "valuta diversa dal contesto o ignota, motivo richiesto")

    def test_different_period_not_summed(self):
        a = complete(); a["flows"][1]["period"] = "2026-02"
        self.bad(a, "periodo diverso")

    def test_partial_values_rejected_in_null_position(self):
        a = sample(); p = by(a, "positions", "POS-02"); p["opening"] = 150000
        self.bad(a, "nessun parziale in una posizione incompleta")

    def test_opening_must_match_balance(self):
        a = complete(); a["positions"][0]["opening"] = 99000
        self.bad(a, "diverso dal saldo CAS-01")

    def test_opening_needs_one_origin(self):
        a = complete(); a["positions"][0]["opening_balance_id"] = None
        self.bad(a, "esattamente uno tra")

    def test_chained_opening_from_previous_position(self):
        a = sample(); by(a, "positions", "POS-02")["opening"] = 100000
        self.bad(a, "diverso dal saldo finale di POS-01")

    def test_forecast_is_hypothesis(self):
        a = sample(); by(a, "flows", "FLW-01")["status"] = "DICHIARATO"
        self.bad(a, "forecast true) ha stato IPOTESI")

    def test_position_takes_weakest_status(self):
        a = sample(); by(a, "positions", "POS-01")["status"] = "DICHIARATO"
        self.bad(a, "atteso IPOTESI")
        a = complete(); a["positions"][0]["status"] = "DICHIARATO"
        self.bad(a, "atteso VERIFICATO")

    def test_position_currency_must_be_declared(self):
        a = sample(); a["context"]["currency"] = None
        self.bad(a, "valuta del contesto null")

    def test_balance_not_after_as_of(self):
        a = sample(); by(a, "balances", "CAS-01")["balance_date"] = "2026-03-01"
        self.bad(a, "successivo alla data di riferimento")

    def test_due_date_inside_horizon(self):
        a = sample(); by(a, "flows", "FLW-01")["due_date"] = "2026-06-30"
        self.bad(a, "fuori dall'orizzonte")

    def test_due_date_iso(self):
        a = sample(); by(a, "flows", "FLW-01")["due_date"] = "fine mese"
        self.bad(a, "data ISO")

    def test_peak_need_recomputed(self):
        a = complete(); a["balances"][0]["amount"] = 10000
        p = a["positions"][0]; p["opening"] = 10000; p["closing"] = -5000
        a["peak_need"]["value"] = 1
        self.bad(a, "diverso dal valore ricalcolato")
        a["peak_need"]["value"] = 5000
        self.assertEqual(validate(a), [])

    def test_peak_need_null_when_positions_incomplete(self):
        a = sample(); a["peak_need"] = {"value": 0, "status": "DICHIARATO", "reason": None}
        self.bad(a, "il valore deve essere null")

    # esiti
    def test_complete_passes(self):
        self.assertEqual(validate(complete()), [])

    def test_complete_rejects_forecast(self):
        a = complete(); f = a["flows"][0]; f["forecast"] = True; f["status"] = "IPOTESI"; f["source"] = None
        a["positions"][0]["status"] = "IPOTESI"; a["peak_need"]["status"] = "IPOTESI"
        self.bad(a, "una previsione è IPOTESI")

    def test_complete_rejects_declared_only(self):
        a = complete(); b = a["balances"][0]; b["status"] = "DICHIARATO"; b["source"]["examined"] = False
        a["positions"][0]["status"] = "DICHIARATO"; a["peak_need"]["status"] = "DICHIARATO"
        self.bad(a, "COMPLETO richiede dati VERIFICATI")

    def test_complete_rejects_foreign_currency(self):
        a = complete(); a["balances"][0]["currency"] = "USD"
        self.bad(a, "COMPLETO incompatibile con valuta non omogenea")

    def test_complete_rejects_unknown_account(self):
        a = complete(); a["balances"][0]["account"] = None; a["balances"][0]["reason"] = "conto non indicato"
        self.bad(a, "conto non indicato")

    def test_complete_rejects_open_gap_and_reconciliation(self):
        a = complete(); a["gaps"] = [{"id": "GAP-01", "item": "x", "closing_data": "y", "status": "MANCANTE"}]
        self.bad(a, "lacune aperte")
        a = complete(); a["reconciliations"] = [{"id": "REC-01", "check": "c", "status": "DA_CONFERMARE", "note": "n", "source": None}]
        self.bad(a, "riconciliazione non confermata")

    def test_complete_requires_positions(self):
        a = complete(); a["positions"] = []; a["peak_need"] = None
        self.bad(a, "almeno una posizione")

    def test_blocked_by_data_with_computed_position_rejected(self):
        a = sample(); a["outcome"] = "BLOCCATO_DA_DATI"; a["outcome_reason"] = "mancano dati"
        self.bad(a, "BLOCCATO_DA_DATI incompatibile")
        a["positions"] = [by(a, "positions", "POS-02")]
        a["positions"][0].update(opening=None, opening_position_id=None)
        self.assertEqual([e for e in validate(a) if "BLOCCATO_DA_DATI" in e], [])

    def test_blocked_by_sources_only_with_conflict(self):
        a = sample(); a["outcome"] = "BLOCCATO_DA_FONTI"; a["outcome_reason"] = "saldi in conflitto"
        self.bad(a, "BLOCCATO_DA_FONTI incompatibile")  # una posizione è calcolata: PARZIALE
        a["positions"] = [by(a, "positions", "POS-02")]
        a["positions"][0].update(opening=None, inflows=None, opening_position_id=None)
        # documento citato e non fornito: non è un conflitto fra fonti, l'esito è BLOCCATO_DA_DATI
        self.bad(a, "BLOCCATO_DA_FONTI solo con un dato essenziale in CONFLITTO_FONTI")
        c = by(a, "balances", "CAS-01")
        c.update(amount=None, status="CONFLITTO_FONTI", reason="due fonti discordanti", source=None,
                 sources=[{"ref": "Estratto conto demo", "date": "2025-12-31", "amount": 120000},
                          {"ref": "File di tesoreria demo", "date": "2025-12-31", "amount": 118500}])
        self.assertEqual([e for e in validate(a) if "BLOCCATO_DA_FONTI" in e], [])
        a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual([e for e in validate(a) if "outcome" in e], [])
        a["outcome"] = "PARZIALE"
        self.bad(a, "PARZIALE richiede almeno un risultato")

    def test_undated_balance_is_declared_but_not_used(self):
        # documento citato ma non fornito («abbiamo 90.000 EUR»): DICHIARATO, examined false, data null con motivo
        a = sample(); c = by(a, "balances", "CAS-01")
        c.update(balance_date=None, reason="Data del saldo non indicata; estratto citato e non fornito",
                 source={"ref": "Messaggio utente del 2026-01-04 (estratto citato, non fornito)", "date": None, "examined": False})
        self.bad(a, "senza data (balance_date null): non apre una posizione")
        c["reason"] = None
        self.bad(a, "saldo senza data (balance_date null), motivo richiesto")

    # garanzie e giudizi
    def test_no_guarantee_rating_threshold_or_advice(self):
        for key in ("soglia", "rating", "garanzia", "raccomandazione", "consulenza"):
            a = sample(); a[key] = 1
            self.bad(a, "campo non ammesso")
        a = sample(); a["gaps"][0]["item"] = "La liquidità garantita non è dimostrata"
        self.bad(a, "conclusione di merito, garanzia")

    def test_duplicate_and_bad_ids(self):
        a = sample(); a["flows"][1]["id"] = "FLW-01"
        self.bad(a, "id duplicato")
        a = sample(); a["flows"][1]["id"] = "X"
        self.bad(a, "formato XX-nn")

    def test_flow_category_and_direction(self):
        a = sample(); by(a, "flows", "FLW-01")["category"] = "VARIE"
        self.bad(a, "category")
        a = sample(); by(a, "flows", "FLW-01")["direction"] = "entrata"
        self.bad(a, "direction")

    # --- correzioni dopo la prima prova con agente isolato ---
    def test_due_date_null_allowed_with_declared_period(self):
        a = sample(); f = by(a, "flows", "FLW-01"); f["due_date"] = None
        self.assertEqual(validate(a), [])
        f = by(a, "flows", "FLW-02"); f["due_date"] = None
        self.assertEqual(validate(a), [])

    def test_due_date_null_without_period_still_needs_missing_status(self):
        a = sample(); f = by(a, "flows", "FLW-02"); f.update(due_date=None, period=None, reason="periodo non indicato")
        self.bad(a, "dati mancanti (null)")
        f["status"] = "MANCANTE"; f["source"] = None
        self.assertFalse([e for e in validate(a) if "FLW-02: dati mancanti" in e])

    def test_due_period_month(self):
        a = sample(); f = by(a, "flows", "FLW-01"); f.update(due_date=None, due_period="2026-01")
        self.assertEqual(validate(a), [])
        f["due_period"] = "gennaio"
        self.bad(a, "due_period: mese YYYY-MM")
        f["due_period"] = "2026-06"
        self.bad(a, "due_period: 2026-06 fuori dall'orizzonte")
        f.update(due_date="2026-01-31", due_period="2026-02")
        self.bad(a, "non coincide con il mese")

    def test_complete_requires_due_date_and_category(self):
        a = complete(); by(a, "flows", "FLW-01")["due_date"] = None
        self.bad(a, "scadenza (due_date) non indicata")
        a = complete(); by(a, "flows", "FLW-01")["category"] = None
        self.bad(a, "categoria non indicata")

    def test_category_null_allowed_with_reason_but_not_invented(self):
        a = sample(); f = by(a, "flows", "FLW-02"); f["category"] = None
        self.bad(a, "categoria null, motivo richiesto")
        f["reason"] = "Categoria non indicata dall'utente"
        self.assertEqual(validate(a), [])
        f["category"] = "VARIE"
        self.bad(a, "category")

    def test_future_balance_only_as_forecast(self):
        a = sample(); b = by(a, "balances", "CAS-01"); b["balance_date"] = "2026-01-31"
        self.bad(a, "una cassa futura si registra come previsione")
        b.update(forecast=True, status="IPOTESI", reason="Saldo atteso a fine mese dichiarato dall'utente", source=None)
        self.assertFalse([e for e in validate(a) if "CAS-01" in e and "balance_date" in e])
        b["status"] = "DICHIARATO"
        self.bad(a, "saldo previsto (forecast true) ha stato IPOTESI o DA_CONFERMARE")
        b.update(status="IPOTESI", balance_date="2026-01-04")
        self.bad(a, "un saldo previsto ha balance_date successiva")

    def test_forecast_balance_blocks_complete(self):
        a = complete(); b = by(a, "balances", "CAS-01")
        b.update(forecast=True, balance_date="2026-01-31", status="IPOTESI", reason="previsto")
        self.bad(a, "COMPLETO")

    def test_forecast_flow_with_missing_amount_allowed(self):
        a = sample(); f = by(a, "flows", "FLW-05"); f["forecast"] = True
        self.assertEqual(validate(a), [])
        f.update(status="DICHIARATO", amount=1000, due_date=None, reason=None)
        self.bad(a, "forecast true) ha stato IPOTESI")

    def test_declared_zero_flow_allowed_and_computes(self):
        a = sample(); f = by(a, "flows", "FLW-03"); f["amount"] = 0
        p = by(a, "positions", "POS-01"); p["outflows"] = 60000; p["closing"] = 150000
        self.assertEqual(validate(a), [])

    def test_conflict_sources_report_amounts(self):
        a = sample(); b = by(a, "balances", "CAS-02")
        s1 = dict(SRC, amount=52000); s2 = dict(SRC2, amount=48000)
        b.update(status="CONFLITTO_FONTI", reason="Banca e gestionale divergono", sources=[s1, s2])
        self.assertEqual(validate(a), [])
        s2["amount"] = 52000
        self.bad(a, "importi riportati dalle fonti coincidono")
        s2["amount"] = "48 mila"
        self.bad(a, "sources[1].amount")

    def test_scenario_flows_and_positions(self):
        a = sample()
        a["flows"].append({"id": "FLW-06", "direction": "incasso", "category": "CLIENTI", "description": "Incasso spostato di un mese",
                           "period": "2026-02", "currency": "EUR", "amount": 90000, "due_date": None, "due_period": "2026-02",
                           "forecast": True, "scenario": "ritardo cliente 1 mese", "status": "IPOTESI",
                           "reason": "Scenario con parametro dell'utente", "source": None})
        a["positions"].append({"id": "POS-03", "period": "2026-01", "scenario": "ritardo cliente 1 mese", "currency": "EUR",
                               "opening_balance_id": "CAS-01", "opening_position_id": None, "flow_ids": ["FLW-02", "FLW-03"],
                               "opening": None, "inflows": None, "outflows": None, "closing": None,
                               "status": "MANCANTE", "reason": "Nessun incasso di gennaio nello scenario"})
        self.assertEqual(validate(a), [])
        # un flusso di scenario non entra in una posizione base
        by(a, "positions", "POS-02")["flow_ids"].append("FLW-06")
        self.bad(a, "appartiene allo scenario")
        by(a, "positions", "POS-02")["flow_ids"].remove("FLW-06")
        # un flusso di scenario è sempre IPOTESI con forecast true
        by(a, "flows", "FLW-06").update(status="DICHIARATO", source=dict(SRC, examined=False))
        self.bad(a, "flusso di scenario")

    def test_scenario_position_is_always_hypothesis_and_not_in_peak(self):
        a = complete()
        a["flows"][0].update(status="IPOTESI", forecast=True, source=None)
        a["positions"][0].update(status="IPOTESI")
        a["positions"].append(dict(a["positions"][0], id="POS-02", scenario="alt", status="DICHIARATO"))
        a["outcome"] = "PARZIALE"; a["outcome_reason"] = "scenario"; a["peak_need"] = {"value": 0, "status": "IPOTESI", "reason": None}
        self.bad(a, "atteso IPOTESI")
        a["positions"][1]["status"] = "IPOTESI"
        self.assertFalse([e for e in validate(a) if "peak_need" in e or "POS-02" in e])

    def test_placeholder_only_whole_value_rejected(self):
        a = sample(); a["gaps"][0]["item"] = "Saldo del conto CAS-02 non indicato nel messaggio"
        self.assertEqual(validate(a), [])
        a["gaps"][0]["item"] = "non indicato"
        self.bad(a, "intero valore del campo")


if __name__ == "__main__":
    unittest.main()
