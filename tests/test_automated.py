"""Автотесты приложения анализа данных. Лабораторная работа 2."""

import math
from pathlib import Path

import pytest

from app.analyzer import DataAnalyzer
from lab1_blackbox import run

ROOT = Path(__file__).resolve().parents[1]
ORDERS = ROOT / "data" / "orders.csv"


def write_csv(tmp_path: Path, text: str) -> DataAnalyzer:
    path = tmp_path / "data.csv"
    path.write_text(text, encoding="utf-8")
    analyzer = DataAnalyzer()
    analyzer.load(str(path))
    return analyzer


def test_blackbox_catalog_passes():
    """Тот же каталог случаев, что и в лабораторной 1, гоняется автоматически."""
    protocol = run()
    failed = [row for row in protocol.rows if row["status"] != "ПРОЙДЕН"]
    assert failed == []
    assert len(protocol.rows) == 32


def test_sample_orders_shape():
    analyzer = DataAnalyzer()
    dataset = analyzer.load(str(ORDERS))
    assert len(dataset) == 18
    assert "price" in dataset.headers
    stats = analyzer.describe_column("quantity")
    assert stats.count == 18
    assert stats.minimum == 1
    assert stats.maximum == 40


def test_mean_of_known_prices_subset(tmp_path: Path):
    analyzer = write_csv(tmp_path, "price\n10\n20\n30\n")
    stats = analyzer.describe_column("price")
    assert stats.mean == pytest.approx(20)
    assert stats.median == pytest.approx(20)
    assert stats.stdev == pytest.approx(10)


def test_comma_decimal_and_spaces(tmp_path: Path):
    # Запятая внутри кавычек — десятичный разделитель, а не разделитель CSV.
    analyzer = write_csv(tmp_path, 'price\n"1 990"\n"2,5"\n')
    stats = analyzer.describe_column("price")
    assert stats.count == 2
    assert stats.mean == pytest.approx((1990 + 2.5) / 2)


@pytest.mark.parametrize(
    ("func", "expected"),
    [
        ("count", {"Север": 2, "Юг": 1}),
        ("min", {"Север": 5, "Юг": 10}),
        ("max", {"Север": 7, "Юг": 10}),
        ("mean", {"Север": 6, "Юг": 10}),
    ],
)
def test_group_functions(tmp_path: Path, func, expected):
    analyzer = write_csv(tmp_path, "region,qty\nСевер,5\nСевер,7\nЮг,10\n")
    rows = analyzer.aggregate("region", "qty", func)
    got = {row["group"]: row["value"] for row in rows}
    assert got.keys() == expected.keys()
    for key, value in expected.items():
        assert got[key] == pytest.approx(value)


def test_group_on_empty_dataset(tmp_path: Path):
    analyzer = write_csv(tmp_path, "region,qty\n")
    assert analyzer.aggregate("region", "qty", "count") == []


def test_filter_does_not_change_source(tmp_path: Path):
    analyzer = write_csv(tmp_path, "qty\n1\n2\n3\n")
    filtered = analyzer.filter_rows("qty", ">", "1")
    assert len(filtered) == 2
    assert len(analyzer.dataset) == 3


def test_filter_empty_query(tmp_path: Path):
    analyzer = write_csv(tmp_path, "qty\n1\n")
    with pytest.raises(ValueError, match="Пустое значение"):
        analyzer.filter_rows("qty", "=", "   ")


def test_contains_is_case_insensitive(tmp_path: Path):
    analyzer = write_csv(tmp_path, "name\nСевер\nЮГ\n")
    filtered = analyzer.filter_rows("name", "содержит", "Юг")
    assert [row["name"] for row in filtered.rows] == ["ЮГ"]


def test_correlation_skips_incomplete_pairs(tmp_path: Path):
    analyzer = write_csv(tmp_path, "x,y\n1,2\n2,\n3,6\n")
    assert analyzer.correlate("x", "y") == pytest.approx(1)


def test_correlation_length_guard_inside_service():
    with pytest.raises(ValueError, match="Ряды разной длины"):
        DataAnalyzer().correlation.pearson([1, 2], [1])


def test_outliers_row_numbers(tmp_path: Path):
    analyzer = write_csv(tmp_path, "v\n1\n2\n3\n4\n5\n100\n")
    report = analyzer.find_outliers("v")
    assert [hit.row_number for hit in report.hits] == [6]
    assert report.hits[0].value == 100
    assert report.lower_fence == pytest.approx(-2.5)
    assert report.upper_fence == pytest.approx(9.5)


def test_just_above_fence_is_outlier(tmp_path: Path):
    analyzer = write_csv(tmp_path, "v\n1\n2\n2\n3\n5\n6\n6\n12.01\n")
    report = analyzer.find_outliers("v")
    assert len(report.hits) == 1
    assert report.hits[0].value == pytest.approx(12.01)


def test_overview_mentions_numeric_and_text_columns():
    analyzer = DataAnalyzer()
    analyzer.load(str(ORDERS))
    text = analyzer.overview()
    assert "Строк: 18" in text
    assert "quantity:" in text
    assert "нечисловой столбец" in text


def test_sample_stdev_formula(tmp_path: Path):
    analyzer = write_csv(tmp_path, "v\n1\n2\n3\n4\n5\n")
    stats = analyzer.describe_column("v")
    assert stats.stdev == pytest.approx(math.sqrt(2.5))


def test_duplicate_column(tmp_path: Path):
    path = tmp_path / "dup.csv"
    path.write_text("a,a\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Повторяющийся столбец"):
        DataAnalyzer().load(str(path))


def test_gui_window_builds():
    import tkinter as tk

    from app.gui import AnalysisApp

    root = tk.Tk()
    root.withdraw()
    try:
        app = AnalysisApp(root)
        app.load_path(str(ORDERS))
        assert app.analyzer.dataset is not None
        assert len(app.analyzer.dataset) == 18
        app.show_overview()
        content = app.log.get("1.0", "end")
        assert "Сводка" in content
        assert "Строк: 18" in content
    finally:
        root.destroy()
