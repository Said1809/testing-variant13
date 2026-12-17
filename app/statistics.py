"""Описательная статистика числового ряда."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class StatsResult:
    count: int
    missing: int
    minimum: float
    maximum: float
    mean: float
    median: float
    stdev: float
    q1: float
    q3: float

    def as_text(self) -> str:
        return (
            f"n={self.count}, пропуски={self.missing}, "
            f"min={fmt(self.minimum)}, max={fmt(self.maximum)}, "
            f"среднее={fmt(self.mean)}, медиана={fmt(self.median)}, "
            f"СКО={fmt(self.stdev)}, Q1={fmt(self.q1)}, Q3={fmt(self.q3)}"
        )


def fmt(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.4f}"


def mean(values: list[float]) -> float:
    if not values:
        raise ValueError("Нет значений для среднего")
    return sum(values) / len(values)


def median(values: list[float]) -> float:
    """Медиана: при чётном n — среднее двух центральных значений."""
    if not values:
        raise ValueError("Нет значений для медианы")
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def quartiles(values: list[float]) -> tuple[float, float, float]:
    """Q1, медиана, Q3.

    При нечётном n центральный элемент в половины не входит.
    При одном значении Q1 = Q3 = это значение.
    """
    if not values:
        raise ValueError("Нет значений для квартилей")
    ordered = sorted(values)
    if len(ordered) == 1:
        only = ordered[0]
        return only, only, only
    mid = len(ordered) // 2
    if len(ordered) % 2 == 1:
        lower, upper = ordered[:mid], ordered[mid + 1 :]
    else:
        lower, upper = ordered[:mid], ordered[mid:]
    return median(lower), median(ordered), median(upper)


def sample_stdev(values: list[float]) -> float:
    """Выборочное СКО (деление на n − 1). Для n < 2 возвращается 0."""
    n = len(values)
    if n < 2:
        return 0.0
    center = mean(values)
    variance = sum((item - center) ** 2 for item in values) / (n - 1)
    return math.sqrt(variance)


class StatisticsService:
    """Расчёт описательных статистик по списку чисел."""

    def describe(self, values: list[float], missing: int = 0) -> StatsResult:
        if missing < 0:
            raise ValueError("Число пропусков не может быть отрицательным")
        if not values:
            raise ValueError("Столбец не содержит числовых значений")
        q1, med, q3 = quartiles(values)
        return StatsResult(
            count=len(values),
            missing=missing,
            minimum=min(values),
            maximum=max(values),
            mean=mean(values),
            median=med,
            stdev=sample_stdev(values),
            q1=q1,
            q3=q3,
        )
