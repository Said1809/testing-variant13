"""Unit-тестирование отдельных модулей. Лабораторная работа 5.

Проверяются единицы кода по отдельности: numbers, statistics, queries, dataset.
Фасад DataAnalyzer и окно в каталог не входят — это уровень выше unit.

Запуск:
    python lab5_unit.py
"""

from __future__ import annotations

import json
import math
import tempfile
from datetime import date
from pathlib import Path

from app.dataset import Dataset
from app.numbers import try_parse_number
from app.queries import Correlation, GroupAggregator, OutlierFinder, RowFilter
from app.statistics import StatisticsService, mean, median, quartiles, sample_stdev

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "protocol"
TOL = 1e-9


def close(a: float, b: float) -> bool:
    return abs(a - b) <= TOL


class Protocol:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, case_id: str, unit: str, given: str, expected: str, actual: str, ok: bool) -> None:
        self.rows.append(
            {
                "id": case_id,
                "class": unit,
                "input": given,
                "expected": expected,
                "actual": actual,
                "status": "ПРОЙДЕН" if ok else "НЕ ПРОЙДЕН",
            }
        )

    def failed(self) -> int:
        return sum(1 for row in self.rows if row["status"] != "ПРОЙДЕН")


def check(protocol: Protocol, case_id: str, unit: str, given: str, expected: str, action) -> None:
    try:
        actual, ok = action()
    except Exception as exc:
        actual, ok = f"{type(exc).__name__}: {exc}", False
    protocol.add(case_id, unit, given, expected, actual, ok)


def table(headers: list[str], rows: list[list[str]]) -> Dataset:
    return Dataset(headers, [dict(zip(headers, row)) for row in rows])


def run_cases() -> Protocol:
    protocol = Protocol()
    stats = StatisticsService()
    row_filter = RowFilter()
    grouper = GroupAggregator()
    correlation = Correlation()
    outliers = OutlierFinder()

    # --- numbers.try_parse_number ---
    def parse_blank():
        values = [try_parse_number(""), try_parse_number(None), try_parse_number("abc"), try_parse_number("-")]
        ok = values == [None, None, None, None]
        return str(values), ok

    check(
        protocol,
        "UNIT-01",
        "numbers.try_parse_number",
        "ячейка «12,5»",
        "12.5",
        lambda: (str(try_parse_number("12,5")), close(try_parse_number("12,5"), 12.5)),
    )
    check(
        protocol,
        "UNIT-02",
        "numbers.try_parse_number",
        "ячейка «1 990»",
        "1990.0",
        lambda: (str(try_parse_number("1 990")), close(try_parse_number("1 990"), 1990.0)),
    )
    check(
        protocol,
        "UNIT-03",
        "numbers.try_parse_number",
        "'' / None / 'abc' / '-'",
        "четыре раза None",
        parse_blank,
    )

    # --- statistics pure functions ---
    check(
        protocol,
        "UNIT-04",
        "statistics.mean / median / sample_stdev",
        "ряд 1,2,3,4,5",
        "mean=3, median=3, stdev=sqrt(2.5)",
        lambda: (
            f"mean={mean([1, 2, 3, 4, 5])}, median={median([1, 2, 3, 4, 5])}, stdev={sample_stdev([1, 2, 3, 4, 5]):.6f}",
            close(mean([1, 2, 3, 4, 5]), 3)
            and close(median([1, 2, 3, 4, 5]), 3)
            and close(sample_stdev([1, 2, 3, 4, 5]), math.sqrt(2.5)),
        ),
    )
    check(
        protocol,
        "UNIT-05",
        "statistics.median",
        "чётный ряд 10,20",
        "15",
        lambda: (str(median([10, 20])), close(median([10, 20]), 15)),
    )
    check(
        protocol,
        "UNIT-06",
        "statistics.quartiles",
        "1,2,3,4,5 — нечётный n, центр не в половинах",
        "Q1=1.5, Q2=3, Q3=4.5",
        lambda: (
            str(quartiles([1, 2, 3, 4, 5])),
            close(quartiles([1, 2, 3, 4, 5])[0], 1.5)
            and close(quartiles([1, 2, 3, 4, 5])[1], 3)
            and close(quartiles([1, 2, 3, 4, 5])[2], 4.5),
        ),
    )
    check(
        protocol,
        "UNIT-07",
        "statistics.sample_stdev",
        "один элемент",
        "0.0",
        lambda: (str(sample_stdev([10])), close(sample_stdev([10]), 0.0)),
    )
    check(
        protocol,
        "UNIT-08",
        "StatisticsService.describe",
        "values=[1,2,3], missing=2",
        "n=3, missing=2, mean=2, median=2",
        lambda: (
            stats.describe([1, 2, 3], missing=2).as_text(),
            stats.describe([1, 2, 3], missing=2).count == 3
            and stats.describe([1, 2, 3], missing=2).missing == 2
            and close(stats.describe([1, 2, 3], missing=2).mean, 2)
            and close(stats.describe([1, 2, 3], missing=2).median, 2),
        ),
    )
    check(
        protocol,
        "UNIT-09",
        "StatisticsService.describe",
        "пустой список",
        "ValueError: Столбец не содержит числовых значений",
        lambda: _expect_error(lambda: stats.describe([]), "не содержит числовых значений"),
    )

    # --- RowFilter ---
    data = table(["qty", "name"], [["5", "Север"], ["10", "Юг"], ["15", "Север"]])
    check(
        protocol,
        "UNIT-10",
        "RowFilter.apply",
        "qty > 10 на [5,10,15]",
        "1 строка со значением 15; исходный набор 3 строки",
        lambda: _filter_gt(row_filter, data),
    )
    check(
        protocol,
        "UNIT-11",
        "RowFilter.apply",
        "name содержит «сев» без учёта регистра",
        "2 строки: Север, Север",
        lambda: (
            str([row["name"] for row in row_filter.apply(data, "name", "содержит", "сев").rows]),
            [row["name"] for row in row_filter.apply(data, "name", "содержит", "сев").rows] == ["Север", "Север"],
        ),
    )
    check(
        protocol,
        "UNIT-12",
        "RowFilter.apply",
        "оператор «??»",
        "ValueError: Неизвестный оператор",
        lambda: _expect_error(lambda: row_filter.apply(data, "qty", "??", "1"), "Неизвестный оператор"),
    )

    # --- GroupAggregator ---
    groups = table(["region", "qty"], [["Север", "5"], ["Север", "7"], ["Юг", "10"], ["Юг", "нет"]])
    check(
        protocol,
        "UNIT-13",
        "GroupAggregator.aggregate",
        "sum(qty) по region",
        "Север=12, Юг=10",
        lambda: _group_sum(grouper, groups),
    )
    check(
        protocol,
        "UNIT-14",
        "GroupAggregator.aggregate",
        "mean при полном отсутствии чисел в группе",
        "значение None для пустой числовой группы",
        lambda: _group_empty_mean(grouper),
    )

    # --- Correlation ---
    check(
        protocol,
        "UNIT-15",
        "Correlation.pearson",
        "x=1,2,3 и y=2,4,6",
        "r=1",
        lambda: (f"{correlation.pearson([1, 2, 3], [2, 4, 6]):.6f}", close(correlation.pearson([1, 2, 3], [2, 4, 6]), 1.0)),
    )
    check(
        protocol,
        "UNIT-16",
        "Correlation.pearson",
        "x=1,2,3 и y=1,1,1",
        "ValueError: нулевая дисперсия",
        lambda: _expect_error(lambda: correlation.pearson([1, 2, 3], [1, 1, 1]), "Нулевая дисперсия"),
    )
    check(
        protocol,
        "UNIT-17",
        "Correlation.pearson",
        "ряды разной длины",
        "ValueError: Ряды разной длины",
        lambda: _expect_error(lambda: correlation.pearson([1, 2], [1]), "Ряды разной длины"),
    )

    # --- OutlierFinder ---
    check(
        protocol,
        "UNIT-18",
        "OutlierFinder.find",
        "индексы (0..5) значения 1,2,3,4,5,100",
        "один выброс: строка 6 = 100, ограждение [-2.5; 9.5]",
        lambda: _outlier_case(outliers),
    )
    check(
        protocol,
        "UNIT-19",
        "OutlierFinder.find",
        "три точки",
        "ValueError: нужно не меньше 4",
        lambda: _expect_error(lambda: outliers.find([(0, 1), (1, 2), (2, 3)]), "не меньше 4"),
    )
    check(
        protocol,
        "UNIT-20",
        "OutlierFinder.find",
        "значение ровно на верхнем ограждении",
        "выбросов 0",
        lambda: _fence_boundary(outliers),
    )

    # --- Dataset unit ---
    check(
        protocol,
        "UNIT-21",
        "Dataset.numeric_series",
        "столбец value: 1, пусто, 3, abc",
        "числа [1,3], пропуски 2",
        lambda: _numeric_series_case(),
    )
    check(
        protocol,
        "UNIT-22",
        "Dataset.copy",
        "изменение копии",
        "исходные строки не меняются",
        lambda: _copy_isolation(),
    )
    check(
        protocol,
        "UNIT-23",
        "Dataset.from_csv",
        "повторяющийся заголовок a,a",
        "ValueError: Повторяющийся столбец",
        lambda: _dup_header(),
    )
    check(
        protocol,
        "UNIT-24",
        "Dataset.require_column",
        "столбец «нет»",
        "ValueError: Столбец не найден",
        lambda: _expect_error(lambda: table(["a"], [["1"]]).require_column("нет"), "Столбец не найден"),
    )

    return protocol


def _expect_error(action, needle: str):
    try:
        action()
    except ValueError as exc:
        text = str(exc)
        return text, needle in text
    return "ошибки не было", False


def _filter_gt(row_filter: RowFilter, data: Dataset):
    filtered = row_filter.apply(data, "qty", ">", "10")
    ok = len(filtered) == 1 and filtered.rows[0]["qty"] == "15" and len(data) == 3
    return f"фильтр={len(filtered)}, исходный={len(data)}, значение={filtered.rows[0]['qty']}", ok


def _group_sum(grouper: GroupAggregator, data: Dataset):
    rows = grouper.aggregate(data, "region", "qty", "sum")
    got = {row["group"]: row["value"] for row in rows}
    ok = close(got["Север"], 12) and close(got["Юг"], 10)
    return str(got), ok


def _group_empty_mean(grouper: GroupAggregator):
    data = table(["g", "v"], [["A", "x"], ["A", "y"]])
    rows = grouper.aggregate(data, "g", "v", "mean")
    ok = len(rows) == 1 and rows[0]["value"] is None
    return str(rows), ok


def _outlier_case(finder: OutlierFinder):
    indexed = [(i, float(v)) for i, v in enumerate([1, 2, 3, 4, 5, 100])]
    report = finder.find(indexed)
    ok = (
        len(report.hits) == 1
        and report.hits[0].row_number == 6
        and close(report.hits[0].value, 100)
        and close(report.lower_fence, -2.5)
        and close(report.upper_fence, 9.5)
    )
    return report.as_text(), ok


def _fence_boundary(finder: OutlierFinder):
    # Для ряда 1,2,2,3,5,6,6,12 Q1=2, Q3=6, IQR=4, верх=12. Значение 12 на ограждении.
    indexed = [(i, v) for i, v in enumerate([1.0, 2.0, 2.0, 3.0, 5.0, 6.0, 6.0, 12.0])]
    report = finder.find(indexed)
    ok = len(report.hits) == 0 and close(report.upper_fence, 12.0)
    return f"hits={len(report.hits)}, upper={report.upper_fence}", ok


def _numeric_series_case():
    data = table(["value"], [["1"], [""], ["3"], ["abc"]])
    values, missing = data.numeric_series("value")
    ok = values == [1.0, 3.0] and missing == 2
    return f"values={values}, missing={missing}", ok


def _copy_isolation():
    original = table(["a"], [["1"]])
    copied = original.copy()
    copied.rows[0]["a"] = "changed"
    ok = original.rows[0]["a"] == "1" and copied.rows[0]["a"] == "changed"
    return f"original={original.rows[0]['a']}, copy={copied.rows[0]['a']}", ok


def _dup_header():
    path = Path(tempfile.mkdtemp()) / "dup.csv"
    path.write_text("a,a\n1,2\n", encoding="utf-8")
    return _expect_error(lambda: Dataset.from_csv(str(path)), "Повторяющийся столбец")


def save(protocol: Protocol) -> None:
    OUT_DIR.mkdir(exist_ok=True)
    today = date.today().strftime("%d.%m.%Y")
    payload = {
        "date": today,
        "method": "Unit-тестирование",
        "passed": sum(1 for row in protocol.rows if row["status"] == "ПРОЙДЕН"),
        "failed": protocol.failed(),
        "cases": protocol.rows,
        "units": sorted({row["class"] for row in protocol.rows}),
    }
    (OUT_DIR / "lab5_protocol.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "ПРОТОКОЛ UNIT-ТЕСТИРОВАНИЯ",
        "Приложение: Интерактивный анализ набора данных",
        "Вариант: 13",
        f"Дата: {today}",
        f"Всего: {len(protocol.rows)}, пройдено: {payload['passed']}, не пройдено: {payload['failed']}",
        "Модули: " + ", ".join(payload["units"]),
        "",
    ]
    for row in protocol.rows:
        lines.extend(
            [
                f"{row['id']} | {row['status']}",
                f"Unit: {row['class']}",
                f"Вход: {row['input']}",
                f"Ожидалось: {row['expected']}",
                f"Получено: {row['actual']}",
                "",
            ]
        )
    (OUT_DIR / "lab5_protocol.txt").write_text("\n".join(lines), encoding="utf-8")


def execute() -> Protocol:
    protocol = run_cases()
    save(protocol)
    return protocol


if __name__ == "__main__":
    result = execute()
    print(f"lab5: {len(result.rows) - result.failed()}/{len(result.rows)} ({OUT_DIR / 'lab5_protocol.txt'})")
    if result.failed():
        for row in result.rows:
            if row["status"] != "ПРОЙДЕН":
                print("FAIL", row["id"], row["actual"])
        raise SystemExit(1)
