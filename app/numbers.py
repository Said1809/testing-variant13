"""Разбор чисел из ячеек CSV."""


def try_parse_number(text: str | None) -> float | None:
    """Вернуть float либо None, если ячейка пустая или нечисловая.

    Пробелы между разрядами убираются, десятичная запятая заменяется точкой.
    """
    if text is None:
        return None
    cleaned = text.strip().replace(" ", "").replace(",", ".")
    if cleaned == "" or cleaned in {"-", ".", "-."}:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None
