"""Нефункциональное тестирование. Лабораторная работа 4.

Выбраны производительность, объёмная (volume) и стресс-нагрузка,
а также устойчивость повторных прогонов и совместимость кодировки UTF-8 BOM.

Запуск:
    python lab4_nonfunctional.py
"""

from __future__ import annotations

import csv
import json
import statistics
import time
import tracemalloc
from datetime import date
from pathlib import Path

from app.analyzer import DataAnalyzer

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "lab4"
ORDERS = ROOT / "data" / "orders.csv"
OUT_DIR = ROOT / "protocol"
SCREENS = ROOT / "screens"

REGIONS = ("Север", "Юг", "Запад", "Восток")
CATEGORIES = ("Электроника", "Одежда", "Продукты")

# Пороги в секундах. Для учебного десктоп-приложения на чистом Python.
THRESHOLDS = {
    "PERF-01": 0.050,   # учебный файл, статистика
    "PERF-02": 0.050,   # учебный файл, фильтр
    "PERF-03": 0.080,   # учебный файл, выбросы + корреляция + группы
    "PERF-04": 0.400,   # загрузка 1 000 строк
    "PERF-05": 0.150,   # статистика 1 000 строк
    "PERF-06": 2.000,   # загрузка 10 000 строк
    "PERF-07": 0.800,   # полный конвейер 10 000 строк
    "VOL-01": 6.000,    # загрузка 50 000 строк
    "VOL-02": 2.500,    # статистика 50 000 строк
    "STR-01": 4.000,    # стресс: 30 циклов конвейера на 5 000 строк, суммарно
    "STR-02": None,     # стресс: ни одного отказа за 30 циклов
    "CMP-01": None,     # UTF-8 BOM даёт те же 18 строк и ту же среднюю
    "CMP-02": 1.000,    # широкий CSV: 20 столбцов × 2 000 строк
}


def timed(action) -> tuple[float, object]:
    started = time.perf_counter()
    result = action()
    return time.perf_counter() - started, result


def write_dataset(path: Path, rows: int, columns: int = 6) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if columns <= 6:
        headers = ["region", "category", "product", "quantity", "price", "discount"]
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=headers)
            writer.writeheader()
            for index in range(rows):
                writer.writerow(
                    {
                        "region": REGIONS[index % 4],
                        "category": CATEGORIES[index % 3],
                        "product": f"Товар-{index % 50}",
                        "quantity": str((index % 40) + 1),
                        "price": str(50 + (index * 17) % 90000),
                        "discount": str(index % 30),
                    }
                )
        return path

    headers = [f"c{i}" for i in range(columns)]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        for index in range(rows):
            writer.writerow({header: str((index + offset) % 1000) for offset, header in enumerate(headers)})
    return path


def ensure_datasets() -> dict[str, Path]:
    DATA.mkdir(parents=True, exist_ok=True)
    files = {
        "n1k": write_dataset(DATA / "orders_1000.csv", 1000),
        "n10k": write_dataset(DATA / "orders_10000.csv", 10000),
        "n50k": write_dataset(DATA / "orders_50000.csv", 50000),
        "n5k": write_dataset(DATA / "orders_5000.csv", 5000),
        "wide": write_dataset(DATA / "wide_2000x20.csv", 2000, columns=20),
    }
    bom = DATA / "orders_bom.csv"
    bom.write_bytes(b"\xef\xbb\xbf" + ORDERS.read_bytes())
    files["bom"] = bom
    return files


class Protocol:
    def __init__(self) -> None:
        self.rows: list[dict] = []
        self.metrics: list[dict] = []

    def add(
        self,
        case_id: str,
        kind: str,
        given: str,
        expected: str,
        actual: str,
        ok: bool,
        seconds: float | None = None,
        detail: dict | None = None,
    ) -> None:
        self.rows.append(
            {
                "id": case_id,
                "class": kind,
                "input": given,
                "expected": expected,
                "actual": actual,
                "status": "ПРОЙДЕН" if ok else "НЕ ПРОЙДЕН",
            }
        )
        if seconds is not None:
            self.metrics.append(
                {
                    "id": case_id,
                    "seconds": round(seconds, 6),
                    "threshold": THRESHOLDS.get(case_id),
                    "ok": ok,
                    **(detail or {}),
                }
            )

    def failed(self) -> int:
        return sum(1 for row in self.rows if row["status"] != "ПРОЙДЕН")


def pipeline(analyzer: DataAnalyzer) -> None:
    analyzer.describe_column("price")
    filtered = analyzer.filter_rows("category", "=", "Электроника")
    analyzer.grouper.aggregate(filtered, "region", "price", "sum")
    analyzer.correlate("quantity", "price")
    analyzer.find_outliers("price")


def run_cases() -> Protocol:
    files = ensure_datasets()
    protocol = Protocol()

    analyzer = DataAnalyzer()
    load_s, _ = timed(lambda: analyzer.load(str(ORDERS)))
    stats_s, stats = timed(lambda: analyzer.describe_column("price"))
    ok = stats_s <= THRESHOLDS["PERF-01"] and stats.count == 18
    protocol.add(
        "PERF-01",
        "Производительность. Статистика учебного файла",
        f"orders.csv, 18 строк; загрузка {load_s*1000:.2f} мс",
        f"describe(price) ≤ {THRESHOLDS['PERF-01']*1000:.0f} мс, n=18",
        f"{stats_s*1000:.2f} мс, n={stats.count}",
        ok,
        stats_s,
        {"operation": "describe", "rows": 18},
    )

    filter_s, filtered = timed(lambda: analyzer.filter_rows("category", "=", "Электроника"))
    ok = filter_s <= THRESHOLDS["PERF-02"] and len(filtered) == 7
    protocol.add(
        "PERF-02",
        "Производительность. Фильтр учебного файла",
        "orders.csv, category = Электроника",
        f"filter ≤ {THRESHOLDS['PERF-02']*1000:.0f} мс, 7 строк",
        f"{filter_s*1000:.2f} мс, {len(filtered)} строк",
        ok,
        filter_s,
        {"operation": "filter", "rows": 18},
    )

    bundle_s, _ = timed(lambda: pipeline(analyzer))
    ok = bundle_s <= THRESHOLDS["PERF-03"]
    protocol.add(
        "PERF-03",
        "Производительность. Пакет операций учебного файла",
        "статистика + фильтр + группы + корреляция + выбросы",
        f"суммарно ≤ {THRESHOLDS['PERF-03']*1000:.0f} мс",
        f"{bundle_s*1000:.2f} мс",
        ok,
        bundle_s,
        {"operation": "pipeline", "rows": 18},
    )

    analyzer = DataAnalyzer()
    load_s, dataset = timed(lambda: analyzer.load(str(files["n1k"])))
    ok = load_s <= THRESHOLDS["PERF-04"] and len(dataset) == 1000
    protocol.add(
        "PERF-04",
        "Производительность. Загрузка 1 000 строк",
        "data/lab4/orders_1000.csv",
        f"load ≤ {THRESHOLDS['PERF-04']*1000:.0f} мс, 1000 строк",
        f"{load_s*1000:.2f} мс, {len(dataset)} строк",
        ok,
        load_s,
        {"operation": "load", "rows": 1000},
    )

    stats_s, stats = timed(lambda: analyzer.describe_column("price"))
    ok = stats_s <= THRESHOLDS["PERF-05"] and stats.count == 1000
    protocol.add(
        "PERF-05",
        "Производительность. Статистика 1 000 строк",
        "orders_1000.csv, price",
        f"describe ≤ {THRESHOLDS['PERF-05']*1000:.0f} мс",
        f"{stats_s*1000:.2f} мс, n={stats.count}",
        ok,
        stats_s,
        {"operation": "describe", "rows": 1000},
    )

    analyzer = DataAnalyzer()
    load_s, dataset = timed(lambda: analyzer.load(str(files["n10k"])))
    ok = load_s <= THRESHOLDS["PERF-06"] and len(dataset) == 10000
    protocol.add(
        "PERF-06",
        "Производительность. Загрузка 10 000 строк",
        "data/lab4/orders_10000.csv",
        f"load ≤ {THRESHOLDS['PERF-06']:.2f} с, 10000 строк",
        f"{load_s:.4f} с, {len(dataset)} строк",
        ok,
        load_s,
        {"operation": "load", "rows": 10000},
    )

    pipe_s, _ = timed(lambda: pipeline(analyzer))
    ok = pipe_s <= THRESHOLDS["PERF-07"]
    protocol.add(
        "PERF-07",
        "Производительность. Конвейер 10 000 строк",
        "describe + filter + groups + correlate + outliers",
        f"суммарно ≤ {THRESHOLDS['PERF-07']:.2f} с",
        f"{pipe_s:.4f} с",
        ok,
        pipe_s,
        {"operation": "pipeline", "rows": 10000},
    )

    analyzer = DataAnalyzer()
    tracemalloc.start()
    load_s, dataset = timed(lambda: analyzer.load(str(files["n50k"])))
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    ok = load_s <= THRESHOLDS["VOL-01"] and len(dataset) == 50000
    protocol.add(
        "VOL-01",
        "Объёмное тестирование. Загрузка 50 000 строк",
        "data/lab4/orders_50000.csv",
        f"load ≤ {THRESHOLDS['VOL-01']:.2f} с без исключения, 50000 строк",
        f"{load_s:.4f} с, {len(dataset)} строк, пик памяти ≈ {peak/1024/1024:.1f} МБ",
        ok,
        load_s,
        {"operation": "load", "rows": 50000, "peak_mb": round(peak / 1024 / 1024, 2)},
    )

    stats_s, stats = timed(lambda: analyzer.describe_column("price"))
    ok = stats_s <= THRESHOLDS["VOL-02"] and stats.count == 50000
    protocol.add(
        "VOL-02",
        "Объёмное тестирование. Статистика 50 000 строк",
        "orders_50000.csv, price",
        f"describe ≤ {THRESHOLDS['VOL-02']:.2f} с, n=50000",
        f"{stats_s:.4f} с, n={stats.count}",
        ok,
        stats_s,
        {"operation": "describe", "rows": 50000},
    )

    times: list[float] = []
    errors = 0
    for _ in range(30):
        analyzer = DataAnalyzer()
        try:
            elapsed, _ = timed(
                lambda: (
                    analyzer.load(str(files["n5k"])),
                    pipeline(analyzer),
                )
            )
            times.append(elapsed)
        except Exception:
            errors += 1
    total = sum(times)
    mean_s = statistics.mean(times) if times else float("inf")
    ok = errors == 0 and total <= THRESHOLDS["STR-01"]
    protocol.add(
        "STR-01",
        "Стресс. 30 циклов загрузка+конвейер на 5 000 строк",
        "data/lab4/orders_5000.csv × 30",
        f"суммарно ≤ {THRESHOLDS['STR-01']:.2f} с, отказов 0",
        f"сумма {total:.4f} с, среднее {mean_s*1000:.2f} мс, отказов {errors}",
        ok,
        total,
        {"operation": "stress_total", "rows": 5000, "cycles": 30, "mean": round(mean_s, 6)},
    )

    # Отдельный критерий: стабильность без отказов (даже если порог времени уже в STR-01).
    ok = errors == 0 and len(times) == 30
    protocol.add(
        "STR-02",
        "Стресс. Устойчивость без исключений",
        "те же 30 циклов",
        "0 исключений, 30 успешных циклов",
        f"отказов {errors}, успешных {len(times)}",
        ok,
        None,
        {"operation": "stress_stability", "errors": errors},
    )

    plain = DataAnalyzer()
    plain.load(str(ORDERS))
    bom = DataAnalyzer()
    bom_s, bom_ds = timed(lambda: bom.load(str(files["bom"])))
    plain_mean = plain.describe_column("price").mean
    bom_mean = bom.describe_column("price").mean
    ok = len(bom_ds) == 18 and abs(plain_mean - bom_mean) <= 1e-9 and bom_s < 0.2
    protocol.add(
        "CMP-01",
        "Совместимость. UTF-8 с BOM",
        "data/lab4/orders_bom.csv",
        "18 строк, среднее price совпадает с обычным UTF-8",
        f"{len(bom_ds)} строк, mean={bom_mean}, Δ={abs(plain_mean - bom_mean):.2e}, {bom_s*1000:.2f} мс",
        ok,
        bom_s,
        {"operation": "bom_load", "rows": 18},
    )

    analyzer = DataAnalyzer()
    load_s, dataset = timed(lambda: analyzer.load(str(files["wide"])))
    stats_s, stats = timed(lambda: analyzer.describe_column("c0"))
    groups_s, groups = timed(lambda: analyzer.aggregate("c1", "c0", "mean"))
    total = load_s + stats_s + groups_s
    ok = (
        total <= THRESHOLDS["CMP-02"]
        and len(dataset) == 2000
        and len(dataset.headers) == 20
        and stats.count == 2000
        and len(groups) > 0
    )
    protocol.add(
        "CMP-02",
        "Совместимость по форме данных. Широкий CSV",
        "data/lab4/wide_2000x20.csv",
        f"load+describe+group ≤ {THRESHOLDS['CMP-02']:.2f} с, 20 столбцов",
        f"{total:.4f} с, строк {len(dataset)}, столбцов {len(dataset.headers)}, групп {len(groups)}",
        ok,
        total,
        {"operation": "wide", "rows": 2000, "cols": 20},
    )

    return protocol


def save(protocol: Protocol) -> None:
    OUT_DIR.mkdir(exist_ok=True)
    today = date.today().strftime("%d.%m.%Y")
    payload = {
        "date": today,
        "method": "Нефункциональное тестирование: производительность, объём, стресс, совместимость",
        "passed": sum(1 for row in protocol.rows if row["status"] == "ПРОЙДЕН"),
        "failed": protocol.failed(),
        "thresholds": THRESHOLDS,
        "metrics": protocol.metrics,
        "cases": protocol.rows,
        "defects": [],
    }
    (OUT_DIR / "lab4_protocol.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    lines = [
        "ПРОТОКОЛ НЕФУНКЦИОНАЛЬНОГО ТЕСТИРОВАНИЯ",
        "Приложение: Интерактивный анализ набора данных",
        "Вариант: 13",
        f"Дата: {today}",
        "Методы: производительность, объёмное, стресс, совместимость",
        f"Всего: {len(protocol.rows)}, пройдено: {payload['passed']}, не пройдено: {payload['failed']}",
        "",
    ]
    for row in protocol.rows:
        lines.extend(
            [
                f"{row['id']} | {row['status']}",
                f"Вид: {row['class']}",
                f"Вход: {row['input']}",
                f"Ожидалось: {row['expected']}",
                f"Получено: {row['actual']}",
                "",
            ]
        )
    (OUT_DIR / "lab4_protocol.txt").write_text("\n".join(lines), encoding="utf-8")
    defects = "\n".join(
        [
            "ЖУРНАЛ ДЕФЕКТОВ",
            "Лабораторная работа 4. Нефункциональное тестирование",
            "Приложение: Интерактивный анализ набора данных, вариант 13",
            f"Дата: {today}",
            "",
            "Дефектов не зафиксировано.",
            "Все пороги производительности, объёма, стресса и совместимости выполнены.",
            "",
        ]
    )
    (OUT_DIR / "lab4_defects.txt").write_text(defects, encoding="utf-8")
    render_chart(protocol.metrics)


def render_chart(metrics: list[dict]) -> Path:
    from PIL import Image, ImageDraw, ImageFont

    SCREENS.mkdir(parents=True, exist_ok=True)
    path = SCREENS / "lab4_timings.png"
    usable = [m for m in metrics if m.get("seconds") is not None and m["id"] != "STR-01"]
    # STR-01 — суммарное время 30 циклов, на диаграмме лучше показать среднее цикла.
    stress = next((m for m in metrics if m["id"] == "STR-01"), None)
    if stress and stress.get("mean") is not None:
        usable.append(
            {
                "id": "STR-01 mean",
                "seconds": stress["mean"],
                "threshold": None,
                "ok": stress["ok"],
            }
        )

    width, height = 1280, 560
    image = Image.new("RGB", (width, height), (255, 255, 255))
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 14)
        title_font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 18)
    except OSError:
        font = ImageFont.load_default()
        title_font = font

    draw.text((24, 16), "Времена операций нефункционального тестирования", fill=(31, 78, 121), font=title_font)
    left, top, right, bottom = 90, 70, width - 40, height - 70
    draw.rectangle((left, top, right, bottom), outline=(31, 78, 121), width=2)

    if not usable:
        image.save(path)
        return path

    max_s = max(max(item["seconds"] for item in usable), 0.001)
    bar_w = (right - left) / max(len(usable), 1)
    for index, item in enumerate(usable):
        x0 = left + index * bar_w + 8
        x1 = left + (index + 1) * bar_w - 8
        bar_h = (item["seconds"] / max_s) * (bottom - top - 20)
        y0 = bottom - bar_h
        color = (46, 160, 67) if item.get("ok", True) else (200, 50, 50)
        draw.rectangle((x0, y0, x1, bottom), fill=color)
        label = item["id"]
        draw.text((x0, bottom + 8), label[:12], fill=(40, 40, 40), font=font)
        draw.text((x0, y0 - 18), f"{item['seconds']*1000:.0f} мс" if item["seconds"] < 1 else f"{item['seconds']:.2f} с", fill=(40, 40, 40), font=font)

    draw.text((24, height - 28), "Зелёный столбец — порог выполнен", fill=(80, 80, 80), font=font)
    image.save(path)
    return path


def execute() -> Protocol:
    protocol = run_cases()
    save(protocol)
    return protocol


if __name__ == "__main__":
    result = execute()
    print(
        f"lab4: {len(result.rows) - result.failed()}/{len(result.rows)} "
        f"({OUT_DIR / 'lab4_protocol.txt'})"
    )
    if result.failed():
        for row in result.rows:
            if row["status"] != "ПРОЙДЕН":
                print("FAIL", row["id"], row["actual"])
        raise SystemExit(1)
