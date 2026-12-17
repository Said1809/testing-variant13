"""Загрузка и хранение табличного набора данных."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from app.numbers import try_parse_number


class Dataset:
    """Таблица: заголовки и строки-словари со строковыми ячейками."""

    def __init__(self, headers: list[str], rows: list[dict[str, str]]):
        if not headers:
            raise ValueError("Набор данных не содержит столбцов")
        seen: set[str] = set()
        for header in headers:
            if header in seen:
                raise ValueError(f"Повторяющийся столбец: {header}")
            seen.add(header)
        self.headers = list(headers)
        self.rows = rows

    def __len__(self) -> int:
        return len(self.rows)

    def copy(self) -> "Dataset":
        return Dataset(self.headers, [dict(row) for row in self.rows])

    def require_column(self, name: str) -> None:
        if name not in self.headers:
            raise ValueError(f"Столбец не найден: {name}")

    def numeric_series(self, name: str) -> tuple[list[float], int]:
        """Числовые значения столбца и число пропущенных ячеек."""
        self.require_column(name)
        values: list[float] = []
        missing = 0
        for row in self.rows:
            number = try_parse_number(row.get(name))
            if number is None:
                missing += 1
            else:
                values.append(number)
        if not values:
            raise ValueError(f"Столбец не содержит числовых значений: {name}")
        return values, missing

    def indexed_numbers(self, name: str) -> list[tuple[int, float]]:
        """Пары (индекс строки, число) без пропусков."""
        self.require_column(name)
        found: list[tuple[int, float]] = []
        for index, row in enumerate(self.rows):
            number = try_parse_number(row.get(name))
            if number is not None:
                found.append((index, number))
        return found

    @classmethod
    def from_csv(cls, path: str) -> "Dataset":
        file_path = Path(path)
        if not file_path.is_file():
            raise ValueError(f"Файл не найден: {path}")
        try:
            text = file_path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Не удалось прочитать файл (ожидается UTF-8)") from exc
        if text.strip() == "":
            raise ValueError("Файл пуст")

        reader = csv.DictReader(io.StringIO(text))
        fieldnames = reader.fieldnames
        if not fieldnames:
            raise ValueError("Набор данных не содержит столбцов")
        if any(name is None or str(name).strip() == "" for name in fieldnames):
            raise ValueError("Пустое имя столбца")

        headers = [str(name).strip() for name in fieldnames]
        rows: list[dict[str, str]] = []
        for raw in reader:
            row: dict[str, str] = {}
            for header, original in zip(headers, fieldnames):
                cell = raw.get(original)
                row[header] = "" if cell is None else cell.strip()
            if any(cell != "" for cell in row.values()):
                rows.append(row)
        return cls(headers, rows)
