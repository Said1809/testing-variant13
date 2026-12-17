"""Протокол тестирования чёрного ящика для варианта 13.

Запуск из корня проекта:
    python lab1_blackbox.py
"""

from __future__ import annotations

import json
import math
import tempfile
from pathlib import Path

from app.analyzer import DataAnalyzer

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "protocol"
TOL = 1e-6


def close(left: float, right: float) -> bool:
    return abs(left - right) <= TOL


class Protocol:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, case_id: str, eq_class: str, given: str, expected: str, actual: str, ok: bool) -> None:
        self.rows.append(
            {
                "id": case_id,
                "class": eq_class,
                "input": given,
                "expected": expected,
                "actual": actual,
                "status": "ПРОЙДЕН" if ok else "НЕ ПРОЙДЕН",
            }
        )

    def failed(self) -> int:
        return sum(1 for row in self.rows if row["status"] != "ПРОЙДЕН")


def load_text(text: str) -> DataAnalyzer:
    directory = tempfile.mkdtemp()
    path = Path(directory) / "case.csv"
    path.write_text(text, encoding="utf-8")
    analyzer = DataAnalyzer()
    analyzer.load(str(path))
    return analyzer


def expect_error(action) -> str | None:
    try:
        action()
    except ValueError as exc:
        return str(exc)
    return None


def run() -> Protocol:
    protocol = Protocol()

    analyzer = load_text("value\n1\n2\n3\n4\n5\n")
    stats = analyzer.describe_column("value")
    expected_std = math.sqrt(2.5)
    ok = (
        stats.count == 5
        and stats.missing == 0
        and stats.minimum == 1
        and stats.maximum == 5
        and close(stats.mean, 3)
        and close(stats.median, 3)
        and close(stats.stdev, expected_std)
        and close(stats.q1, 1.5)
        and close(stats.q3, 4.5)
    )
    protocol.add(
        "ТК-01",
        "КЭ1. Нечётное число значений",
        "value = 1,2,3,4,5",
        "n=5, min=1, max=5, среднее=3, медиана=3, СКО=sqrt(2.5), Q1=1.5, Q3=4.5",
        stats.as_text(),
        ok,
    )

    analyzer = load_text("value\n10\n20\n")
    stats = analyzer.describe_column("value")
    ok = (
        stats.count == 2
        and close(stats.mean, 15)
        and close(stats.median, 15)
        and close(stats.stdev, math.sqrt(50))
        and close(stats.q1, 10)
        and close(stats.q3, 20)
    )
    protocol.add(
        "ТК-02",
        "КЭ2. Граница чётного ряда: n=2",
        "value = 10,20",
        "среднее=15, медиана=15, СКО=sqrt(50), Q1=10, Q3=20",
        stats.as_text(),
        ok,
    )

    analyzer = load_text("value\n10\n")
    stats = analyzer.describe_column("value")
    ok = (
        stats.count == 1
        and stats.missing == 0
        and close(stats.minimum, 10)
        and close(stats.maximum, 10)
        and close(stats.mean, 10)
        and close(stats.median, 10)
        and close(stats.stdev, 0)
        and close(stats.q1, 10)
        and close(stats.q3, 10)
    )
    protocol.add(
        "ТК-03",
        "КЭ3. Граница: одно число",
        "value = 10",
        "n=1, min=max=среднее=медиана=Q1=Q3=10, СКО=0",
        stats.as_text(),
        ok,
    )

    analyzer = load_text("city\nСевер\nЮг\n")
    message = expect_error(lambda: analyzer.describe_column("city"))
    protocol.add(
        "ТК-04",
        "КЭ4. Нет числовых значений",
        "столбец city = Север, Юг",
        "ошибка: столбец не содержит числовых значений",
        message or "ошибки не было",
        message is not None and "не содержит числовых значений" in message,
    )

    analyzer = load_text("id,value\n1,1\n2,\n3,3\n4,н/д\n5,5\n")
    stats = analyzer.describe_column("value")
    ok = stats.count == 3 and stats.missing == 2 and close(stats.mean, 3) and close(stats.median, 3)
    protocol.add(
        "ТК-05",
        "КЭ5. Числа вместе с пропусками",
        "value = 1, пусто, 3, н/д, 5",
        "n=3, пропуски=2, среднее=3, медиана=3",
        stats.as_text(),
        ok,
    )

    analyzer = load_text("value\n1\n2\n")
    message = expect_error(lambda: analyzer.describe_column("price"))
    protocol.add(
        "ТК-06",
        "КЭ6. Столбец отсутствует",
        "запрошен столбец price",
        "ошибка: столбец не найден",
        message or "ошибки не было",
        message is not None and "не найден" in message,
    )

    base = "region,qty\nСевер,5\nЮг,10\nЗапад,15\n"
    checks = [
        ("ТК-07", ">", "15", ["15"]),
        ("ТК-08", ">=", "10;15", ["10", "15"]),
        ("ТК-09", "<", "5", ["5"]),
        ("ТК-10", "<=", "5;10", ["5", "10"]),
        ("ТК-11", "=", "10", ["10"]),
        ("ТК-12", "!=", "5;15", ["5", "15"]),
    ]
    titles = {
        ">": "КЭ7. Сравнение «больше», порог не входит",
        ">=": "КЭ8. Граница: «больше или равно», порог входит",
        "<": "КЭ9. Сравнение «меньше»",
        "<=": "КЭ10. Граница: «меньше или равно»",
        "=": "КЭ11. Числовое равенство",
        "!=": "КЭ12. Числовое неравенство",
    }
    for case_id, operator, expected_qty, expected_list in checks:
        analyzer = load_text(base)
        filtered = analyzer.filter_rows("qty", operator, "10")
        got = [row["qty"] for row in filtered.rows]
        protocol.add(
            case_id,
            titles[operator],
            f"qty {operator} 10 при значениях 5, 10, 15",
            "qty = " + expected_qty,
            "qty = " + (";".join(got) if got else "пусто"),
            got == expected_list,
        )

    analyzer = load_text(base)
    filtered = analyzer.filter_rows("region", "содержит", "сев")
    got = [row["region"] for row in filtered.rows]
    protocol.add(
        "ТК-13",
        "КЭ13. Подстрока без учёта регистра",
        "region содержит «сев»",
        "Север",
        ", ".join(got) if got else "пусто",
        got == ["Север"],
    )

    analyzer = load_text(base)
    filtered = analyzer.filter_rows("region", "=", "Юг")
    got = [row["region"] for row in filtered.rows]
    protocol.add(
        "ТК-14",
        "КЭ14. Равенство текста",
        "region = Юг",
        "одна строка: Юг",
        ", ".join(got) if got else "пусто",
        got == ["Юг"],
    )

    analyzer = load_text(base)
    message = expect_error(lambda: analyzer.filter_rows("qty", "~~", "10"))
    protocol.add(
        "ТК-15",
        "КЭ15. Недопустимый оператор",
        "оператор ~~",
        "ошибка: неизвестный оператор",
        message or "ошибки не было",
        message is not None and "Неизвестный оператор" in message,
    )

    analyzer = load_text(base)
    message = expect_error(lambda: analyzer.filter_rows("qty", ">", "много"))
    protocol.add(
        "ТК-16",
        "КЭ16. Нечисловой порог у сравнения",
        "qty > много",
        "ошибка: нужно число",
        message or "ошибки не было",
        message is not None and "нужно число" in message,
    )

    analyzer = load_text("region,qty\nСевер,5\nСевер,7\nЮг,10\n")
    groups = analyzer.aggregate("region", "qty", "sum")
    ok = groups == [
        {"group": "Север", "func": "sum", "value": 12.0},
        {"group": "Юг", "func": "sum", "value": 10.0},
    ]
    protocol.add(
        "ТК-17",
        "КЭ17. Сумма по группам",
        "Север: 5 и 7; Юг: 10; функция sum",
        "Север=12, Юг=10",
        analyzer.format_groups(groups),
        ok,
    )

    analyzer = load_text("region,qty\nСевер,5\nЮг,10\n")
    message = expect_error(lambda: analyzer.aggregate("region", "qty", "avg"))
    protocol.add(
        "ТК-18",
        "КЭ18. Неизвестная функция агрегации",
        "функция avg",
        "ошибка: неизвестная функция",
        message or "ошибки не было",
        message is not None and "Неизвестная функция" in message,
    )

    analyzer = load_text("x,y\n1,2\n2,4\n3,6\n")
    value = analyzer.correlate("x", "y")
    protocol.add(
        "ТК-19",
        "КЭ19. Прямая линейная связь",
        "пары (1,2), (2,4), (3,6)",
        "r = 1",
        f"r = {value:.6f}",
        close(value, 1),
    )

    analyzer = load_text("x,y\n1,3\n2,2\n3,1\n")
    value = analyzer.correlate("x", "y")
    protocol.add(
        "ТК-20",
        "КЭ20. Обратная линейная связь",
        "пары (1,3), (2,2), (3,1)",
        "r = -1",
        f"r = {value:.6f}",
        close(value, -1),
    )

    analyzer = load_text("x,y\n5,1\n5,2\n5,3\n")
    message = expect_error(lambda: analyzer.correlate("x", "y"))
    protocol.add(
        "ТК-21",
        "КЭ21. Нулевая дисперсия",
        "x = 5,5,5",
        "ошибка: корреляция не определена",
        message or "ошибки не было",
        message is not None and "Нулевая дисперсия" in message,
    )

    analyzer = load_text("x,y\n1,2\n2,\n")
    message = expect_error(lambda: analyzer.correlate("x", "y"))
    protocol.add(
        "ТК-22",
        "КЭ22. Граница: меньше двух полных пар",
        "полная пара одна, во второй строке пропуск",
        "ошибка: недостаточно пар",
        message or "ошибки не было",
        message is not None and "Недостаточно пар" in message,
    )

    analyzer = load_text("v\n1\n2\n3\n4\n5\n100\n")
    report = analyzer.find_outliers("v")
    values = [hit.value for hit in report.hits]
    protocol.add(
        "ТК-23",
        "КЭ23. Явный выброс за верхним ограждением",
        "v = 1,2,3,4,5,100",
        "выброс: 100",
        "выбросы: " + (", ".join(str(item) for item in values) if values else "нет"),
        values == [100],
    )

    analyzer = load_text("v\n1\n2\n2\n3\n5\n6\n6\n12\n")
    report = analyzer.find_outliers("v")
    on_fence = close(report.upper_fence, 12) and len(report.hits) == 0
    protocol.add(
        "ТК-24",
        "КЭ24. Граница: значение равно верхнему ограждению",
        "v = 1,2,2,3,5,6,6,12",
        "12 не выброс, список пуст",
        f"верх={report.upper_fence:.4f}, выбросов={len(report.hits)}",
        on_fence,
    )

    analyzer = load_text("v\n1\n2\n3\n")
    message = expect_error(lambda: analyzer.find_outliers("v"))
    protocol.add(
        "ТК-25",
        "КЭ25. Граница: меньше 4 чисел",
        "v = 1,2,3",
        "ошибка: недостаточно значений",
        message or "ошибки не было",
        message is not None and "Недостаточно числовых значений" in message,
    )

    analyzer = load_text("v\n5\n5\n5\n5\n")
    report = analyzer.find_outliers("v")
    protocol.add(
        "ТК-26",
        "КЭ26. Все значения равны, IQR = 0",
        "v = 5,5,5,5",
        "выбросов нет",
        f"IQR={report.iqr:.4f}, выбросов={len(report.hits)}",
        close(report.iqr, 0) and len(report.hits) == 0,
    )

    orders = ROOT / "data" / "orders.csv"
    analyzer = DataAnalyzer()
    dataset = analyzer.load(str(orders))
    protocol.add(
        "ТК-27",
        "КЭ27. Корректный CSV учебного набора",
        "data/orders.csv",
        "18 строк, столбцы region, category, product, quantity, price, discount",
        f"строк={len(dataset)}, столбцы={', '.join(dataset.headers)}",
        len(dataset) == 18
        and dataset.headers
        == ["region", "category", "product", "quantity", "price", "discount"],
    )

    message = expect_error(lambda: DataAnalyzer().load(str(ROOT / "data" / "нет_такого.csv")))
    protocol.add(
        "ТК-28",
        "КЭ28. Файл отсутствует",
        "data/нет_такого.csv",
        "ошибка: файл не найден",
        message or "ошибки не было",
        message is not None and "не найден" in message.lower(),
    )

    empty_path = Path(tempfile.mkdtemp()) / "empty.csv"
    empty_path.write_text("", encoding="utf-8")
    message = expect_error(lambda: DataAnalyzer().load(str(empty_path)))
    protocol.add(
        "ТК-29",
        "КЭ29. Пустой файл",
        "файл нулевой длины",
        "ошибка: файл пуст",
        message or "ошибки не было",
        message is not None and "пуст" in message,
    )

    analyzer = load_text("value\n")
    message = expect_error(lambda: analyzer.describe_column("value"))
    protocol.add(
        "ТК-30",
        "КЭ30. В файле только заголовок",
        "CSV: value и ни одной строки",
        "загрузка возможна, статистика — ошибка",
        f"строк={len(analyzer.dataset)}; {message}",
        analyzer.dataset is not None
        and len(analyzer.dataset) == 0
        and message is not None
        and "не содержит числовых значений" in message,
    )

    message = expect_error(lambda: DataAnalyzer().describe_column("value"))
    protocol.add(
        "ТК-31",
        "КЭ31. Анализ до загрузки",
        "describe без load",
        "ошибка: набор данных не загружен",
        message or "ошибки не было",
        message is not None and "не загружен" in message,
    )

    dup_path = Path(tempfile.mkdtemp()) / "dup.csv"
    dup_path.write_text("a,a\n1,2\n", encoding="utf-8")
    message = expect_error(lambda: DataAnalyzer().load(str(dup_path)))
    protocol.add(
        "ТК-32",
        "КЭ32. Повторяющееся имя столбца",
        "заголовок a,a",
        "ошибка: повторяющийся столбец",
        message or "ошибки не было",
        message is not None and "Повторяющийся столбец" in message,
    )
    return protocol


def save(protocol: Protocol) -> None:
    OUT_DIR.mkdir(exist_ok=True)
    payload = {
        "passed": sum(1 for row in protocol.rows if row["status"] == "ПРОЙДЕН"),
        "failed": protocol.failed(),
        "cases": protocol.rows,
    }
    (OUT_DIR / "lab1_protocol.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    lines = [
        "ПРОТОКОЛ ТЕСТИРОВАНИЯ ЧЁРНОГО ЯЩИКА",
        "Приложение: Интерактивный анализ набора данных",
        "Вариант: 13",
        f"Всего: {len(protocol.rows)}, пройдено: {payload['passed']}, не пройдено: {payload['failed']}",
        "",
    ]
    for row in protocol.rows:
        lines.extend(
            [
                f"{row['id']} | {row['status']}",
                f"Класс: {row['class']}",
                f"Вход: {row['input']}",
                f"Ожидалось: {row['expected']}",
                f"Получено: {row['actual']}",
                "",
            ]
        )
    text = "\n".join(lines)
    (OUT_DIR / "lab1_protocol.txt").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    result = run()
    save(result)
    if result.failed():
        raise SystemExit(1)
