"""Motore di calcolo del repo (solo standard library).

Ogni funzione è deterministica, accetta solo numeri finiti (mai None, bool o testo: un dato mancante
non è 0 e non entra in un calcolo) e non converte valute né periodi. Le schede e i validatori usano
queste funzioni per tutti i calcoli: rapporti, giorni, somme, posizioni nette, differenze, prodotti e medie.
"""
import math


def _finite(*values):
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError('finite numeric input required')


def _checked(result):
    if not math.isfinite(result):
        raise ValueError('overflow')
    return result


def ratio(numerator, denominator):
    """Rapporto; None (non calcolabile) se il denominatore non è positivo."""
    _finite(numerator, denominator)
    if denominator <= 0:
        return None
    return _checked(numerator / denominator)


def days(balance, turnover, period_days):
    """Giorni (DSO, DIO, DPO) = saldo / flusso x giorni del periodo dichiarati."""
    if type(period_days) is not int or period_days <= 0:
        raise ValueError('positive integer period required')
    result = ratio(balance, turnover)
    if balance < 0:
        raise ValueError('negative balance')
    if result is None:
        return None
    return _checked(result * period_days)


def total(values):
    """Somma di importi noti; None con elenco vuoto (nessuno zero dedotto)."""
    values = list(values)
    if not values:
        return None
    _finite(*values)
    return _checked(math.fsum(values))


def sum_same_currency(items):
    """Somma di coppie (importo, valuta) nella stessa valuta dichiarata.

    Restituisce (totale, valuta); None con elenco vuoto. Errore se una valuta è assente o diversa:
    nessuna conversione automatica.
    """
    items = list(items)
    if not items:
        return None
    currencies = set()
    for item in items:
        if not isinstance(item, (tuple, list)) or len(item) != 2:
            raise ValueError('pairs (amount, currency) required')
        amount, currency = item
        _finite(amount)
        if not isinstance(currency, str) or not currency.strip():
            raise ValueError('declared currency required')
        currencies.add(currency.strip().upper())
    if len(currencies) != 1:
        raise ValueError('different currencies: no automatic conversion')
    return total(a for a, _ in items), currencies.pop()


def signed_sum(terms):
    """Somma algebrica di coppie (segno, importo) con segno +1 o -1; None con elenco vuoto."""
    terms = list(terms)
    if not terms:
        return None
    values = []
    for term in terms:
        if not isinstance(term, (tuple, list)) or len(term) != 2 or term[0] not in (1, -1) or isinstance(term[0], bool):
            raise ValueError('pairs (sign, amount) with sign +1 or -1 required')
        _finite(term[1])
        values.append(term[0] * term[1])
    return total(values)


def net_position(opening, inflows, outflows):
    """Posizione netta di periodo = saldo iniziale + incassi - pagamenti."""
    _finite(opening, inflows, outflows)
    return _checked(opening + inflows - outflows)


def delta(value, reference):
    """Differenza aritmetica value - reference (non è un giudizio)."""
    _finite(value, reference)
    return _checked(value - reference)


def product(a, b):
    """Prodotto (es. volume x prezzo)."""
    _finite(a, b)
    return _checked(a * b)


def average(start, end):
    """Media semplice di due valori dichiarati (inizio e fine periodo); mai con un solo valore."""
    _finite(start, end)
    return _checked((start + end) / 2)
