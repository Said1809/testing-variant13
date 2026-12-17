"""Фильтрация, группировка, корреляция и поиск выбросов."""

from __future__ import annotations

import math
from dataclasses import dataclass

from app.dataset import Dataset
from app.numbers import try_parse_number
from app.statistics import mean, quartiles

OPERATORS = ("=", "!=", ">", "<", ">=", "<=", "содержит")
AGGREGATES = ("count", "sum", "mean", "min", "max")


class RowFilter:
    """Отбор строк по одному условию. Исходный набор не изменяется."""

    def apply(self, dataset: Dataset, column: str, operator: str, raw_value: str) -> Dataset:
        dataset.require_column(column)
        if operator not in OPERATORS:
            raise ValueError(f"Неизвестный оператор: {operator}")
        query = "" if raw_value is None else str(raw_value).strip()
        if query == "":
            raise ValueError("Пустое значение фильтра")

        if operator == "содержит":
            needle = query.casefold()
            matched = [
                dict(row)
                for row in dataset.rows
                if needle in row[column].casefold()
            ]
            return Dataset(dataset.headers, matched)

        query_number = try_parse_number(query)
        if operator in {">", "<", ">=", "<="} and query_number is None:
            raise ValueError(f"Для оператора {operator} нужно число")

        matched: list[dict[str, str]] = []
        for row in dataset.rows:
            if self._matches(row[column], operator, query, query_number):
                matched.append(dict(row))
        return Dataset(dataset.headers, matched)

    def _matches(
        self,
        cell: str,
        operator: str,
        query: str,
        query_number: float | None,
    ) -> bool:
        cell_number = try_parse_number(cell)
        if operator in {">", "<", ">=", "<="}:
            if cell_number is None or query_number is None:
                return False
            return _compare_numbers(cell_number, operator, query_number)

        # Равенство: если оба значения числа — сравнение чисел, иначе строк.
        if query_number is not None and cell_number is not None:
            equal = abs(cell_number - query_number) <= 1e-9
        else:
            equal = cell.strip() == query
        if operator == "=":
            return equal
        return not equal


def _compare_numbers(left: float, operator: str, right: float) -> bool:
    if operator == ">":
        return left > right
    if operator == "<":
        return left < right
    if operator == ">=":
        return left >= right
    if operator == "<=":
        return left <= right
    raise ValueError(f"Неизвестный оператор: {operator}")


class GroupAggregator:
    """Агрегация числового столбца по категориям."""

    def aggregate(
        self,
        dataset: Dataset,
        group_col: str,
        value_col: str,
        func: str,
    ) -> list[dict]:
        dataset.require_column(group_col)
        dataset.require_column(value_col)
        if func not in AGGREGATES:
            raise ValueError(f"Неизвестная функция агрегации: {func}")

        buckets: dict[str, list[str]] = {}
        for row in dataset.rows:
            key = row[group_col].strip() or "(пусто)"
            buckets.setdefault(key, []).append(row[value_col])

        result: list[dict] = []
        for key in sorted(buckets):
            result.append(
                {
                    "group": key,
                    "func": func,
                    "value": self._reduce(buckets[key], func),
                }
            )
        return result

    def _reduce(self, cells: list[str], func: str):
        if func == "count":
            return len(cells)
        numbers = [number for cell in cells if (number := try_parse_number(cell)) is not None]
        if not numbers:
            return None
        if func == "sum":
            return float(sum(numbers))
        if func == "mean":
            return mean(numbers)
        if func == "min":
            return min(numbers)
        if func == "max":
            return max(numbers)
        raise ValueError(f"Неизвестная функция агрегации: {func}")


class Correlation:
    """Коэффициент корреляции Пирсона."""

    def pearson(self, xs: list[float], ys: list[float]) -> float:
        if len(xs) != len(ys):
            raise ValueError("Ряды разной длины")
        if len(xs) < 2:
            raise ValueError("Недостаточно пар для корреляции (нужно не меньше 2)")
        mean_x = mean(xs)
        mean_y = mean(ys)
        numerator = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
        spread_x = math.sqrt(sum((x - mean_x) ** 2 for x in xs))
        spread_y = math.sqrt(sum((y - mean_y) ** 2 for y in ys))
        if spread_x == 0 or spread_y == 0:
            raise ValueError("Нулевая дисперсия, корреляция не определена")
        return numerator / (spread_x * spread_y)


@dataclass(frozen=True)
class OutlierHit:
    row_number: int
    value: float


@dataclass(frozen=True)
class OutlierResult:
    q1: float
    q3: float
    iqr: float
    lower_fence: float
    upper_fence: float
    hits: tuple[OutlierHit, ...]

    def as_text(self) -> str:
        lines = [
            f"Q1={self.q1:.4f}, Q3={self.q3:.4f}, IQR={self.iqr:.4f}",
            f"ограждение [{self.lower_fence:.4f}; {self.upper_fence:.4f}]",
            f"выбросов: {len(self.hits)}",
        ]
        for hit in self.hits:
            lines.append(f"  строка {hit.row_number}: {hit.value}")
        return "\n".join(lines)


class OutlierFinder:
    """Выбросы по правилу 1.5·IQR. Значение на границе выбросом не считается."""

    MULTIPLIER = 1.5
    MIN_POINTS = 4

    def find(self, indexed: list[tuple[int, float]]) -> OutlierResult:
        if len(indexed) < self.MIN_POINTS:
            raise ValueError(
                "Недостаточно числовых значений для поиска выбросов (нужно не меньше 4)"
            )
        values = [value for _, value in indexed]
        q1, _, q3 = quartiles(values)
        iqr = q3 - q1
        lower = q1 - self.MULTIPLIER * iqr
        upper = q3 + self.MULTIPLIER * iqr
        hits = tuple(
            OutlierHit(row_number=index + 1, value=value)
            for index, value in indexed
            if value < lower or value > upper
        )
        return OutlierResult(
            q1=q1,
            q3=q3,
            iqr=iqr,
            lower_fence=lower,
            upper_fence=upper,
            hits=hits,
        )
