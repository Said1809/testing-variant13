"""Фасад анализа: одна точка входа для интерфейса и тестов."""

from __future__ import annotations

from app.dataset import Dataset
from app.numbers import try_parse_number
from app.queries import Correlation, GroupAggregator, OutlierFinder, OutlierResult, RowFilter
from app.statistics import StatisticsService, StatsResult, fmt


class DataAnalyzer:
    """Фасад над загрузкой CSV, статистикой, фильтром, группировкой и выбросами."""

    def __init__(self) -> None:
        self.dataset: Dataset | None = None
        self.statistics = StatisticsService()
        self.row_filter = RowFilter()
        self.grouper = GroupAggregator()
        self.correlation = Correlation()
        self.outlier_finder = OutlierFinder()

    def load(self, path: str) -> Dataset:
        self.dataset = Dataset.from_csv(path)
        return self.dataset

    def _require(self) -> Dataset:
        if self.dataset is None:
            raise ValueError("Набор данных не загружен")
        return self.dataset

    def describe_column(self, name: str) -> StatsResult:
        values, missing = self._require().numeric_series(name)
        return self.statistics.describe(values, missing)

    def filter_rows(self, column: str, operator: str, value: str) -> Dataset:
        return self.row_filter.apply(self._require(), column, operator, value)

    def aggregate(self, group_col: str, value_col: str, func: str) -> list[dict]:
        return self.grouper.aggregate(self._require(), group_col, value_col, func)

    def correlate(self, column_x: str, column_y: str) -> float:
        dataset = self._require()
        dataset.require_column(column_x)
        dataset.require_column(column_y)
        xs: list[float] = []
        ys: list[float] = []
        for row in dataset.rows:
            left = try_parse_number(row[column_x])
            right = try_parse_number(row[column_y])
            if left is None or right is None:
                continue
            xs.append(left)
            ys.append(right)
        return self.correlation.pearson(xs, ys)

    def find_outliers(self, column: str) -> OutlierResult:
        indexed = self._require().indexed_numbers(column)
        return self.outlier_finder.find(indexed)

    def overview(self) -> str:
        """Текстовая сводка по всем столбцам текущего набора."""
        dataset = self._require()
        lines = [
            f"Строк: {len(dataset)}",
            "Столбцы: " + ", ".join(dataset.headers),
            "",
            "Описательная статистика",
        ]
        for name in dataset.headers:
            try:
                stats = self.describe_column(name)
            except ValueError:
                lines.append(f"- {name}: нечисловой столбец")
            else:
                lines.append(f"- {name}: {stats.as_text()}")
        return "\n".join(lines)

    def format_groups(self, rows: list[dict]) -> str:
        if not rows:
            return "Групп нет"
        lines = []
        for row in rows:
            value = row["value"]
            shown = "н/д" if value is None else (str(value) if isinstance(value, int) else fmt(value))
            lines.append(f"{row['group']}: {row['func']} = {shown}")
        return "\n".join(lines)
