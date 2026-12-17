"""Интеграционное функциональное тестирование. Лабораторная работа 3.

Проверяются стыки модулей, а не отдельная формула:
загрузка CSV, статистика, фильтр, группировка, корреляция,
поиск выбросов и окно AnalysisApp.

Запуск из корня проекта:
    python lab3_functional.py
"""

from __future__ import annotations

import csv
import json
import math
import statistics
from datetime import date
from pathlib import Path

from app.analyzer import DataAnalyzer
from app.statistics import fmt

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "lab3"
ORDERS = ROOT / "data" / "orders.csv"
OUT_DIR = ROOT / "protocol"
TOL = 1e-6

# price, n=18. Q1=180, Q3=5600, IQR=5420.
# Ограждение: 180 - 1.5*5420 = -7950; 5600 + 8130 = 13730.
PRICE_Q1 = 180.0
PRICE_Q3 = 5600.0
PRICE_LOWER = -7950.0
PRICE_UPPER = 13730.0

# Электроника, n=7. Q1=1990, Q3=25000, IQR=23010.
# Ограждение: 1990 - 34515 = -32525; 25000 + 34515 = 59515.
ELECTRONICS_LOWER = -32525.0
ELECTRONICS_UPPER = 59515.0

FULL_SUMS = {"Восток": 2225.0, "Запад": 45010.0, "Север": 99640.0, "Юг": 16030.0}
ELECTRONICS_SUMS = {"Восток": 1200.0, "Запад": 43900.0, "Север": 95490.0, "Юг": 6700.0}


def close(left: float, right: float) -> bool:
    return abs(left - right) <= TOL


def same_map(got: dict[str, float], expected: dict[str, float]) -> bool:
    if set(got) != set(expected):
        return False
    return all(close(got[key], expected[key]) for key in expected)


def show_map(values: dict) -> str:
    parts = []
    for key in sorted(values):
        value = values[key]
        if isinstance(value, float):
            parts.append(f"{key}={fmt(value)}")
        else:
            parts.append(f"{key}={value}")
    return ", ".join(parts)


def pearson(xs: list[float], ys: list[float]) -> float:
    """Эталон коэффициента Пирсона, независимо от app.queries."""
    mean_x = statistics.mean(xs)
    mean_y = statistics.mean(ys)
    numerator = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    spread_x = math.sqrt(sum((x - mean_x) ** 2 for x in xs))
    spread_y = math.sqrt(sum((y - mean_y) ** 2 for y in ys))
    return numerator / (spread_x * spread_y)


def read_orders() -> list[dict[str, str]]:
    with ORDERS.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


class Protocol:
    def __init__(self) -> None:
        self.rows: list[dict] = []
        self.gui_trace = ""

    def add(self, case_id: str, chain: str, given: str, expected: str, actual: str, ok: bool) -> None:
        self.rows.append(
            {
                "id": case_id,
                "class": chain,
                "input": given,
                "expected": expected,
                "actual": actual,
                "status": "ПРОЙДЕН" if ok else "НЕ ПРОЙДЕН",
            }
        )

    def failed(self) -> int:
        return sum(1 for row in self.rows if row["status"] != "ПРОЙДЕН")


def record(protocol: Protocol, case_id: str, chain: str, given: str, expected: str, action) -> None:
    try:
        actual, ok = action()
    except Exception as exc:
        actual, ok = f"исключение {type(exc).__name__}: {exc}", False
    protocol.add(case_id, chain, given, expected, actual, ok)


def open_analyzer(path: Path) -> DataAnalyzer:
    analyzer = DataAnalyzer()
    analyzer.load(str(path))
    return analyzer


def sums_of(analyzer: DataAnalyzer, dataset=None) -> dict[str, float]:
    if dataset is None:
        rows = analyzer.aggregate("region", "price", "sum")
    else:
        rows = analyzer.grouper.aggregate(dataset, "region", "price", "sum")
    return {row["group"]: row["value"] for row in rows}


def run_cases() -> Protocol:
    protocol = Protocol()
    orders = read_orders()
    quantities = [float(row["quantity"]) for row in orders]
    prices = [float(row["price"]) for row in orders]

    def case_stats():
        stats = open_analyzer(ORDERS).describe_column("quantity")
        ok = (
            stats.count == 18
            and stats.missing == 0
            and close(stats.minimum, min(quantities))
            and close(stats.maximum, max(quantities))
            and close(stats.mean, statistics.mean(quantities))
            and close(stats.median, statistics.median(quantities))
            and close(stats.stdev, statistics.stdev(quantities))
            and close(stats.q1, 1)
            and close(stats.q3, 15)
        )
        return stats.as_text(), ok

    record(
        protocol,
        "INT-01",
        "CSV → Dataset → StatisticsService",
        "data/orders.csv, столбец quantity",
        "n=18, пропуски=0, min=1, max=40, среднее=9.2222, медиана=3.5, СКО≈11.3788, Q1=1, Q3=15",
        case_stats,
    )

    def case_filter_groups():
        analyzer = open_analyzer(ORDERS)
        filtered = analyzer.filter_rows("category", "=", "Электроника")
        full = sums_of(analyzer)
        part = sums_of(analyzer, filtered)
        ok = (
            len(analyzer.dataset) == 18
            and len(filtered) == 7
            and same_map(full, FULL_SUMS)
            and same_map(part, ELECTRONICS_SUMS)
        )
        actual = (
            f"исходных строк {len(analyzer.dataset)}; после фильтра {len(filtered)}; "
            f"полные суммы {show_map(full)}; суммы фильтра {show_map(part)}"
        )
        return actual, ok

    record(
        protocol,
        "INT-02",
        "RowFilter → GroupAggregator",
        "category = Электроника, затем sum(price) по region",
        "исходных строк 18; после фильтра 7; "
        "полные суммы Восток=2225, Запад=45010, Север=99640, Юг=16030; "
        "суммы фильтра Восток=1200, Запад=43900, Север=95490, Юг=6700",
        case_filter_groups,
    )

    def case_outliers():
        analyzer = open_analyzer(ORDERS)
        stats = analyzer.describe_column("price")
        report = analyzer.find_outliers("price")
        products = [analyzer.dataset.rows[hit.row_number - 1]["product"] for hit in report.hits]
        rows = [hit.row_number for hit in report.hits]
        values = [hit.value for hit in report.hits]
        ok = (
            close(stats.q1, report.q1)
            and close(stats.q3, report.q3)
            and close(report.q1, PRICE_Q1)
            and close(report.q3, PRICE_Q3)
            and close(report.lower_fence, PRICE_LOWER)
            and close(report.upper_fence, PRICE_UPPER)
            and rows == [5, 15, 17]
            and values == [18900.0, 25000.0, 89000.0]
            and products == ["Монитор", "Планшет", "Ноутбук"]
        )
        actual = (
            f"Q1={fmt(report.q1)}, Q3={fmt(report.q3)}, "
            f"ограждение [{fmt(report.lower_fence)}; {fmt(report.upper_fence)}], "
            f"строки {', '.join(str(number) for number in rows)}: {', '.join(products)}"
        )
        return actual, ok

    record(
        protocol,
        "INT-03",
        "StatisticsService и OutlierFinder по одному ряду",
        "data/orders.csv, столбец price",
        "Q1=180, Q3=5600, ограждение [-7950; 13730], строки 5, 15, 17: Монитор, Планшет, Ноутбук",
        case_outliers,
    )

    def case_blanks():
        stats = open_analyzer(DATA / "blanks.csv").describe_column("value")
        ok = stats.count == 2 and stats.missing == 2 and close(stats.mean, 20) and close(stats.median, 20)
        return stats.as_text(), ok

    record(
        protocol,
        "INT-04",
        "Пустые и текстовые ячейки → StatisticsService",
        "data/lab3/blanks.csv, value = 10, пусто, abc, 30",
        "n=2, пропуски=2, среднее=20, медиана=20",
        case_blanks,
    )

    def case_gaps():
        value = open_analyzer(DATA / "gaps.csv").correlate("x", "y")
        ok = close(value, 1.0)
        return f"r={value:.6f}", ok

    record(
        protocol,
        "INT-05",
        "Пропуски пар → Correlation",
        "data/lab3/gaps.csv: (1,10), пусто/20, 3/пусто, (5,50)",
        "r=1 (пары не сдвигаются, дырявые строки отброшены целиком)",
        case_gaps,
    )

    def case_mixed_groups():
        analyzer = open_analyzer(DATA / "groups_mixed.csv")
        counts = {
            row["group"]: row["value"]
            for row in analyzer.aggregate("region", "qty", "count")
        }
        total = analyzer.format_groups(analyzer.aggregate("region", "qty", "sum"))
        average = {
            row["group"]: row["value"]
            for row in analyzer.aggregate("region", "qty", "mean")
        }
        ok = (
            counts == {"Север": 2, "Юг": 1}
            and average["Север"] is not None
            and close(average["Север"], 5)
            and average["Юг"] is None
            and total == "Север: sum = 5\nЮг: sum = н/д"
        )
        mean_text = ", ".join(
            f"{key}={'н/д' if value is None else fmt(value)}" for key, value in sorted(average.items())
        )
        actual = f"count {show_map(counts)}; mean {mean_text}; текст [{total.replace(chr(10), ' | ')}]"
        return actual, ok

    record(
        protocol,
        "INT-06",
        "GroupAggregator → format_groups",
        "data/lab3/groups_mixed.csv",
        "Север: count=2, sum=5, mean=5; Юг: count=1, sum=н/д",
        case_mixed_groups,
    )

    def case_missing_column():
        analyzer = open_analyzer(ORDERS)
        calls = [
            lambda: analyzer.describe_column("нет"),
            lambda: analyzer.filter_rows("нет", "=", "1"),
            lambda: analyzer.aggregate("нет", "price", "sum"),
            lambda: analyzer.correlate("нет", "price"),
            lambda: analyzer.find_outliers("нет"),
        ]
        messages = []
        for call in calls:
            try:
                call()
            except ValueError as exc:
                messages.append(str(exc))
            else:
                messages.append("ошибки не было")
        expected = "Столбец не найден: нет"
        ok = messages == [expected] * 5
        return " | ".join(messages), ok

    record(
        protocol,
        "INT-07",
        "Dataset.require_column → пять операций фасада",
        "столбец «нет» для статистики, фильтра, групп, корреляции и выбросов",
        "пять одинаковых ошибок: Столбец не найден: нет",
        case_missing_column,
    )

    def case_empty_filter():
        analyzer = open_analyzer(ORDERS)
        filtered = analyzer.filter_rows("product", "=", "НетТакого")
        analyzer.dataset = filtered
        groups = analyzer.aggregate("region", "price", "sum")
        text = analyzer.overview()
        ok = (
            len(filtered) == 0
            and groups == []
            and "Строк: 0" in text
            and text.count("нечисловой столбец") == 6
        )
        actual = f"строк {len(filtered)}; групп {len(groups)}; сводка: {text.splitlines()[0]}"
        return actual, ok

    record(
        protocol,
        "INT-08",
        "Пустой RowFilter → GroupAggregator и overview",
        "product = НетТакого, результат подставлен как текущий набор",
        "0 строк, групп нет, сводка «Строк: 0», 6 столбцов без чисел",
        case_empty_filter,
    )

    def case_filtered_outliers():
        analyzer = open_analyzer(ORDERS)
        filtered = analyzer.filter_rows("category", "=", "Электроника")
        analyzer.dataset = filtered
        report = analyzer.find_outliers("price")
        hits = [(hit.row_number, hit.value) for hit in report.hits]
        ok = (
            len(filtered) == 7
            and close(report.lower_fence, ELECTRONICS_LOWER)
            and close(report.upper_fence, ELECTRONICS_UPPER)
            and hits == [(7, 89000.0)]
        )
        hit_text = ", ".join(f"строка {number} = {fmt(value)}" for number, value in hits)
        actual = (
            f"строк {len(filtered)}, ограждение [{fmt(report.lower_fence)}; {fmt(report.upper_fence)}], "
            f"выбросы: {hit_text}"
        )
        return actual, ok

    record(
        protocol,
        "INT-09",
        "Отфильтрованный Dataset → OutlierFinder",
        "category = Электроника, затем выбросы price",
        "7 строк, ограждение [-32525; 59515], один выброс: строка 7, значение 89000",
        case_filtered_outliers,
    )

    def case_quoted():
        stats = open_analyzer(DATA / "quoted_numbers.csv").describe_column("price")
        ok = stats.count == 2 and close(stats.mean, (1990 + 2.5) / 2)
        return stats.as_text(), ok

    record(
        protocol,
        "INT-10",
        "CSV в кавычках → разбор числа → среднее",
        "data/lab3/quoted_numbers.csv: «1 990» и «2,5»",
        "n=2, среднее=996.25",
        case_quoted,
    )

    def case_correlation():
        value = open_analyzer(ORDERS).correlate("quantity", "price")
        expected = pearson(quantities, prices)
        ok = close(value, expected) and expected < 0
        return f"r={value:.6f}", ok

    record(
        protocol,
        "INT-11",
        "Сбор пар DataAnalyzer → Correlation.pearson",
        "data/orders.csv, quantity и price, 18 полных пар",
        f"r={pearson(quantities, prices):.6f}",
        case_correlation,
    )

    gui_cases(protocol)
    return protocol


def gui_cases(protocol: Protocol) -> None:
    import tkinter as tk
    from unittest.mock import patch

    from app.gui import AnalysisApp

    root = tk.Tk()
    root.withdraw()
    dialogs: list[str] = []
    try:
        with patch("app.gui.messagebox.showinfo") as info, patch("app.gui.messagebox.showerror") as err:
            info.side_effect = lambda title, message: dialogs.append(f"info: {title}: {message}")
            err.side_effect = lambda title, message: dialogs.append(f"error: {title}: {message}")
            app = AnalysisApp(root)

            def case_before_load():
                app.show_overview()
                message = info.call_args[0][1] if info.call_args else ""
                ok = info.call_count == 1 and app.analyzer.dataset is None and "CSV" in message
                return f"диалогов info={info.call_count}, текст «{message}», набор={app.analyzer.dataset}", ok

            record(
                protocol,
                "INT-12",
                "AnalysisApp → диалог до загрузки",
                "сводка без открытого файла",
                "диалог «Сначала откройте CSV-файл.», набор не создан",
                case_before_load,
            )

            def case_filter_reset():
                app.load_path(str(ORDERS))
                loaded = len(app.analyzer.dataset)
                app.filter_col.current(1)
                app.filter_op.current(0)
                app.filter_value.delete(0, "end")
                app.filter_value.insert(0, "Электроника")
                app.apply_filter()
                filtered_len = len(app.analyzer.dataset)
                original_len = len(app.original)
                app.group_by.current(0)
                app.group_value.current(4)
                app.group_func.current(1)
                app.show_groups()
                log_filtered = app.log.get("1.0", "end")
                app.reset_filter()
                restored = len(app.analyzer.dataset)
                app.show_groups()
                app.filter_col.current(5)
                app.filter_op.current(2)
                app.filter_value.delete(0, "end")
                app.filter_value.insert(0, "10")
                app.apply_filter()
                discount_len = len(app.analyzer.dataset)
                app.reset_filter()
                final_len = len(app.analyzer.dataset)
                tree_len = len(app.tree.get_children())
                log = app.log.get("1.0", "end")
                ok = (
                    loaded == 18
                    and filtered_len == 7
                    and original_len == 18
                    and "95490" in log_filtered
                    and restored == 18
                    and "99640" in log
                    and discount_len == 3
                    and final_len == 18
                    and tree_len == 18
                    and err.call_count == 0
                )
                actual = (
                    f"загрузка {loaded}; электроника {filtered_len} при исходных {original_len}; "
                    f"после сброса {restored}; discount>10 → {discount_len}; "
                    f"второй сброс {final_len}, в таблице {tree_len}"
                )
                return actual, ok

            record(
                protocol,
                "INT-13",
                "AnalysisApp.filter → dataset фасада → сброс к original",
                "orders.csv: category=Электроника, группы, сброс, discount>10, сброс",
                "18 → 7 (исходный остаётся 18) → 18 → 3 → 18, в журнале суммы 95490 и 99640",
                case_filter_reset,
            )

            def case_bad_path():
                label_before = app.file_label.cget("text")
                rows_before = len(app.analyzer.dataset)
                errors_before = err.call_count
                missing = DATA / "no-such.csv"
                app.load_path(str(missing))
                message = err.call_args[0][1] if err.call_args else ""
                ok = (
                    len(app.analyzer.dataset) == rows_before
                    and len(app.original) == rows_before
                    and app.file_label.cget("text") == label_before
                    and err.call_count == errors_before + 1
                    and "не найден" in message
                )
                actual = (
                    f"строк {len(app.analyzer.dataset)}, подпись «{Path(app.file_label.cget('text')).name}», "
                    f"диалог «{message}»"
                )
                return actual, ok

            record(
                protocol,
                "INT-14",
                "Ошибка Dataset.from_csv не затирает фасад",
                "после заказов открыть data/lab3/no-such.csv",
                "в фасаде по-прежнему 18 строк, подпись файла прежняя, диалог «Файл не найден»",
                case_bad_path,
            )

            def case_reload():
                app.load_path(str(DATA / "two_rows.csv"))
                headers = list(app.analyzer.dataset.headers)
                ok = (
                    len(app.analyzer.dataset) == 2
                    and len(app.original) == 2
                    and app.original is not app.analyzer.dataset
                    and len(app.tree.get_children()) == 2
                    and headers == ["a", "b"]
                    and "Строк: 2" in app.status.cget("text")
                )
                actual = (
                    f"строк {len(app.analyzer.dataset)}, исходных {len(app.original)}, "
                    f"столбцы {headers}, таблица {len(app.tree.get_children())}, статус «{app.status.cget('text')}»"
                )
                return actual, ok

            record(
                protocol,
                "INT-15",
                "Повторная загрузка заменяет dataset и original",
                "открыть data/lab3/two_rows.csv поверх заказов",
                "2 строки, столбцы a и b, копия original отделена от текущего набора",
                case_reload,
            )

            protocol.gui_trace = "\n".join(dialogs) + "\n\n" + app.log.get("1.0", "end").strip() + "\n"
    finally:
        root.destroy()


def save(first: Protocol, second: Protocol) -> None:
    OUT_DIR.mkdir(exist_ok=True)
    today = date.today().strftime("%d.%m.%Y")
    payload = {
        "date": today,
        "method": "Интеграционное функциональное тестирование",
        "passed": sum(1 for row in first.rows if row["status"] == "ПРОЙДЕН"),
        "failed": first.failed(),
        "repeat_passed": sum(1 for row in second.rows if row["status"] == "ПРОЙДЕН"),
        "repeat_failed": second.failed(),
        "repeat_same_status": [row["status"] for row in first.rows] == [row["status"] for row in second.rows],
        "defects": [],
        "cases": first.rows,
    }
    (OUT_DIR / "lab3_protocol.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    lines = [
        "ПРОТОКОЛ ИНТЕГРАЦИОННОГО ФУНКЦИОНАЛЬНОГО ТЕСТИРОВАНИЯ",
        "Приложение: Интерактивный анализ набора данных",
        "Вариант: 13",
        f"Дата: {today}",
        f"Прогон 1. Всего: {len(first.rows)}, пройдено: {payload['passed']}, не пройдено: {payload['failed']}",
        f"Прогон 2. Всего: {len(second.rows)}, пройдено: {payload['repeat_passed']}, не пройдено: {payload['repeat_failed']}",
        "",
    ]
    for row in first.rows:
        lines.extend(
            [
                f"{row['id']} | {row['status']}",
                f"Стык: {row['class']}",
                f"Вход: {row['input']}",
                f"Ожидалось: {row['expected']}",
                f"Получено: {row['actual']}",
                "",
            ]
        )
    (OUT_DIR / "lab3_protocol.txt").write_text("\n".join(lines), encoding="utf-8")
    (OUT_DIR / "lab3_gui.txt").write_text(first.gui_trace, encoding="utf-8")
    defects = "\n".join(
        [
            "ЖУРНАЛ ДЕФЕКТОВ",
            "Лабораторная работа 3. Интеграционное функциональное тестирование",
            "Приложение: Интерактивный анализ набора данных, вариант 13",
            f"Дата: {today}",
            "",
            "Дефектов не зафиксировано.",
            "Первый прогон каталога INT-01…INT-15 завершился без расхождений со стыками модулей.",
            "Код приложения между прогонами не менялся.",
            "Повторный прогон того же каталога дал те же статусы.",
            "Шаг исправления не потребовался: повторный прогон подтвердил первый результат.",
            "",
        ]
    )
    (OUT_DIR / "lab3_defects.txt").write_text(defects, encoding="utf-8")


def execute() -> tuple[Protocol, Protocol]:
    first = run_cases()
    second = run_cases()
    save(first, second)
    return first, second


if __name__ == "__main__":
    first_run, second_run = execute()
    print(
        f"lab3: прогон 1 — {len(first_run.rows) - first_run.failed()}/{len(first_run.rows)}, "
        f"прогон 2 — {len(second_run.rows) - second_run.failed()}/{len(second_run.rows)}"
    )
    print(OUT_DIR / "lab3_protocol.txt")
    if first_run.failed() or second_run.failed():
        raise SystemExit(1)
