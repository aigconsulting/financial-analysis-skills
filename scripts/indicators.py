import math

def ratio(numerator, denominator):
    for value in (numerator, denominator):
        if isinstance(value, bool) or not isinstance(value, (int,float)) or not math.isfinite(value):
            raise ValueError('finite numeric input required')
    if denominator <= 0:
        return None
    result = numerator / denominator
    if not math.isfinite(result):
        raise ValueError('overflow')
    return result

def days(balance, turnover, period_days):
    if type(period_days) is not int or period_days <= 0:
        raise ValueError('positive integer period required')
    result = ratio(balance, turnover)
    if balance < 0:
        raise ValueError('negative balance')
    if result is None:
        return None
    result *= period_days
    if not math.isfinite(result):
        raise ValueError('overflow')
    return result
