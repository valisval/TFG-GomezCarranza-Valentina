from datetime import date, timedelta


def count_days(start: date, end: date, business_days: bool, holidays: frozenset[date] = frozenset()) -> int:
    """Cuenta los dias del rango (inclusive). En dias habiles se excluyen sabados, domingos y `holidays`."""
    total = (end - start).days + 1
    if not business_days:
        return total
    days = (start + timedelta(days=offset) for offset in range(total))
    return sum(1 for day in days if day.weekday() < 5 and day not in holidays)


def period_of(day: date, start_month: int, start_day: int) -> int:
    """Periodo al que pertenece una fecha: el anio Y del ultimo inicio de periodo (start_month/start_day)
    que no supera la fecha. Con inicio 1/1 coincide con el anio calendario."""
    return day.year if (day.month, day.day) >= (start_month, start_day) else day.year - 1


def period_bounds(period: int, start_month: int, start_day: int) -> tuple[date, date]:
    start = date(period, start_month, start_day)
    return start, date(period + 1, start_month, start_day) - timedelta(days=1)


def add_years(day: date, years: int) -> date:
    """Mismo dia y mes, `years` anios despues. Un 29/2 cae el 28/2 en anios no bisiestos."""
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return date(day.year + years, 2, 28)
