"""Консольный контрольный пример на учебном наборе заказов."""

from pathlib import Path

from app.analyzer import DataAnalyzer
from app.statistics import fmt

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "orders.csv"


def main() -> None:
    analyzer = DataAnalyzer()
    analyzer.load(str(DATA))
    print(f"Файл: {DATA.name}")
    print(analyzer.overview())
    print()
    print("Корреляция quantity и price:")
    print(fmt(analyzer.correlate("quantity", "price")))
    print()
    print("Выбросы по столбцу price:")
    print(analyzer.find_outliers("price").as_text())
    print()
    print("Сумма price по регионам:")
    print(analyzer.format_groups(analyzer.aggregate("region", "price", "sum")))
    print()
    electronics = analyzer.filter_rows("category", "=", "Электроника")
    print(f"Фильтр category = Электроника: {len(electronics)} строк")


if __name__ == "__main__":
    main()
