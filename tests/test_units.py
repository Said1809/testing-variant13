"""Unit-тесты модулей. Лабораторная работа 5."""

import math

import pytest

from app.dataset import Dataset
from app.numbers import try_parse_number
from app.queries import Correlation, GroupAggregator, OutlierFinder, RowFilter
from app.statistics import StatisticsService, mean, median, quartiles, sample_stdev
from lab5_unit import run_cases


def test_unit_catalog_passes():
    protocol = run_cases()
    failed = [row["id"] for row in protocol.rows if row["status"] != "ПРОЙДЕН"]
    assert failed == []
    assert len(protocol.rows) == 24


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("12,5", 12.5),
        ("1 990", 1990.0),
        ("-3.5", -3.5),
        ("", None),
        (None, None),
        ("abc", None),
        ("-", None),
    ],
)
def test_try_parse_number_cases(raw, expected):
    assert try_parse_number(raw) == expected


def test_statistics_odd_series():
    assert mean([1, 2, 3, 4, 5]) == 3
    assert median([1, 2, 3, 4, 5]) == 3
    assert sample_stdev([1, 2, 3, 4, 5]) == pytest.approx(math.sqrt(2.5))
    assert quartiles([1, 2, 3, 4, 5]) == (1.5, 3, 4.5)


def test_statistics_service_keeps_missing_count():
    result = StatisticsService().describe([10, 20], missing=3)
    assert result.count == 2
    assert result.missing == 3
    assert result.mean == 15


def test_row_filter_does_not_mutate_source():
    data = Dataset(["v"], [{"v": "1"}, {"v": "2"}, {"v": "3"}])
    filtered = RowFilter().apply(data, "v", ">", "1")
    assert len(filtered) == 2
    assert len(data) == 3


def test_group_sum_skips_non_numeric():
    data = Dataset(
        ["g", "v"],
        [{"g": "A", "v": "5"}, {"g": "A", "v": "x"}, {"g": "B", "v": "10"}],
    )
    rows = {row["group"]: row["value"] for row in GroupAggregator().aggregate(data, "g", "v", "sum")}
    assert rows["A"] == 5
    assert rows["B"] == 10


def test_pearson_perfect_and_guards():
    assert Correlation().pearson([1, 2, 3], [2, 4, 6]) == pytest.approx(1)
    with pytest.raises(ValueError, match="Нулевая дисперсия"):
        Correlation().pearson([1, 2, 3], [1, 1, 1])


def test_outlier_row_numbers_are_one_based():
    report = OutlierFinder().find([(i, float(v)) for i, v in enumerate([1, 2, 3, 4, 5, 100])])
    assert [hit.row_number for hit in report.hits] == [6]


def test_dataset_numeric_series_counts_missing():
    data = Dataset(["v"], [{"v": "1"}, {"v": ""}, {"v": "abc"}, {"v": "4"}])
    values, missing = data.numeric_series("v")
    assert values == [1.0, 4.0]
    assert missing == 2
