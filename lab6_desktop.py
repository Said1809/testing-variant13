"""Тестирование десктоп-приложения. Лабораторная работа 6.

Проверяется окно AnalysisApp (tkinter): состав элементов, диалоги,
сценарии кнопок, таблица, журнал, восстановление после ошибок.

Запуск:
    python lab6_desktop.py
"""

from __future__ import annotations

import json
import time
from datetime import date
from pathlib import Path
from unittest.mock import patch

import tkinter as tk
from PIL import ImageGrab

from app.gui import AnalysisApp

ROOT = Path(__file__).resolve().parent
ORDERS = ROOT / "data" / "orders.csv"
OUT_DIR = ROOT / "protocol"
SCREENS = ROOT / "screens"


class Protocol:
    def __init__(self) -> None:
        self.rows: list[dict] = []
        self.trace: list[str] = []

    def add(self, case_id: str, area: str, given: str, expected: str, actual: str, ok: bool) -> None:
        self.rows.append(
            {
                "id": case_id,
                "class": area,
                "input": given,
                "expected": expected,
                "actual": actual,
                "status": "ПРОЙДЕН" if ok else "НЕ ПРОЙДЕН",
            }
        )

    def failed(self) -> int:
        return sum(1 for row in self.rows if row["status"] != "ПРОЙДЕН")


def check(protocol: Protocol, case_id: str, area: str, given: str, expected: str, action) -> None:
    try:
        actual, ok = action()
    except Exception as exc:
        actual, ok = f"{type(exc).__name__}: {exc}", False
    protocol.add(case_id, area, given, expected, actual, ok)


def find_buttons(widget) -> dict[str, object]:
    found: dict[str, object] = {}

    def walk(node):
        for child in node.winfo_children():
            try:
                text = str(child.cget("text"))
            except tk.TclError:
                text = ""
            if text:
                found[text] = child
            walk(child)

    walk(widget)
    return found


def capture_window(root: tk.Tk, path: Path) -> None:
    root.update_idletasks()
    root.deiconify()
    root.lift()
    root.attributes("-topmost", True)
    root.update()
    time.sleep(0.35)
    x, y = root.winfo_rootx(), root.winfo_rooty()
    w, h = root.winfo_width(), root.winfo_height()
    ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(path)


def run_cases() -> Protocol:
    protocol = Protocol()
    dialogs: list[str] = []
    SCREENS.mkdir(parents=True, exist_ok=True)

    root = tk.Tk()
    root.geometry("1100x700+60+40")
    try:
        with patch("app.gui.messagebox.showinfo") as info, patch("app.gui.messagebox.showerror") as err, patch(
            "app.gui.filedialog.askopenfilename", return_value=str(ORDERS)
        ) as ask:
            info.side_effect = lambda title, message: dialogs.append(f"info|{title}|{message}")
            err.side_effect = lambda title, message: dialogs.append(f"error|{title}|{message}")

            app = AnalysisApp(root)
            root.update()
            buttons = find_buttons(root)

            check(
                protocol,
                "UI-01",
                "Состав окна",
                "создание AnalysisApp",
                "заголовок, minsize, кнопки Открыть/Сброс/Сводка/Статистика/Выбросы/Корреляция/Фильтр/Группы",
                lambda: _window_chrome(root, buttons),
            )

            check(
                protocol,
                "UI-02",
                "Диалог до данных",
                "кнопка «Сводка» без файла",
                "showinfo «Сначала откройте CSV-файл.»",
                lambda: _empty_overview(app, info, dialogs),
            )

            check(
                protocol,
                "UI-03",
                "Открытие через диалог",
                "кнопка «Открыть CSV» → orders.csv",
                "18 строк в таблице и статусе, подпись файла, askopenfilename вызван",
                lambda: _open_via_dialog(app, ask, buttons),
            )
            capture_window(root, SCREENS / "lab6_loaded.png")

            check(
                protocol,
                "UI-04",
                "Заполнение списков столбцов",
                "после загрузки orders.csv",
                "во всех combobox есть region…discount, col_a=price по выбору теста",
                lambda: _columns_filled(app),
            )

            check(
                protocol,
                "UI-05",
                "Статистика из UI",
                "столбец price → «Статистика столбца»",
                "в журнале n=18 и среднее price",
                lambda: _stats_click(app),
            )

            check(
                protocol,
                "UI-06",
                "Выбросы из UI",
                "price → «Выбросы (1.5·IQR)»",
                "в журнале три выброса и ограждение",
                lambda: _outliers_click(app),
            )

            check(
                protocol,
                "UI-07",
                "Корреляция из UI",
                "price и quantity → «Корреляция Пирсона»",
                "в журнале r(price, quantity)",
                lambda: _corr_click(app),
            )

            check(
                protocol,
                "UI-08",
                "Фильтр и таблица",
                "category = Электроника",
                "осталось 7 строк в фасаде, таблице и статусе",
                lambda: _filter_electronics(app),
            )
            capture_window(root, SCREENS / "lab6_filtered.png")

            check(
                protocol,
                "UI-09",
                "Группировка на фильтре",
                "region / price / sum при активном фильтре",
                "в журнале Север=95490",
                lambda: _groups_filtered(app),
            )

            check(
                protocol,
                "UI-10",
                "Сброс фильтра",
                "кнопка «Сбросить фильтр»",
                "снова 18 строк, original не потерян",
                lambda: _reset_filter(app),
            )

            check(
                protocol,
                "UI-11",
                "Ошибка операции в UI",
                "статистика текстового столбца region",
                "showerror и запись в журнал, таблица на месте",
                lambda: _stats_error(app, err, dialogs),
            )

            check(
                protocol,
                "UI-12",
                "Ошибка загрузки в UI",
                "load_path несуществующего файла",
                "диалог ошибки, текущие 18 строк сохранены",
                lambda: _bad_load(app, err),
            )

            check(
                protocol,
                "UI-13",
                "Повторная загрузка",
                "data/lab3/two_rows.csv",
                "2 строки, столбцы a/b, дерево обновлено",
                lambda: _reload_small(app),
            )

            check(
                protocol,
                "UI-14",
                "Сводка после данных",
                "кнопка «Сводка»",
                "в журнале «Строк: 2» и список столбцов",
                lambda: _overview_after(app),
            )

            check(
                protocol,
                "UI-15",
                "Журнал накапливает события",
                "последовательность действий сессии",
                "в тексте есть Загружен / Фильтр / Группировка / ошибка",
                lambda: _log_history(app),
            )

            protocol.trace = list(dialogs)
            protocol.trace.append("--- LOG ---")
            protocol.trace.append(app.log.get("1.0", "end").strip())
            capture_window(root, SCREENS / "lab6_final.png")
    finally:
        root.destroy()

    return protocol


def _window_chrome(root: tk.Tk, buttons: dict[str, object]):
    needed = [
        "Открыть CSV",
        "Сбросить фильтр",
        "Сводка",
        "Статистика столбца",
        "Выбросы (1.5·IQR)",
        "Корреляция Пирсона",
        "Применить фильтр",
        "Посчитать группы",
    ]
    missing = [name for name in needed if name not in buttons]
    ok = (
        root.title() == "Интерактивный анализ набора данных"
        and root.minsize() == (980, 640)
        and not missing
    )
    return f"title={root.title()}, minsize={root.minsize()}, missing={missing}", ok


def _empty_overview(app: AnalysisApp, info, dialogs: list[str]):
    before = info.call_count
    app.show_overview()
    ok = (
        info.call_count == before + 1
        and app.analyzer.dataset is None
        and "CSV" in info.call_args[0][1]
    )
    return dialogs[-1] if dialogs else "нет диалога", ok


def _open_via_dialog(app: AnalysisApp, ask, buttons: dict[str, object]):
    buttons["Открыть CSV"].invoke()
    app.root.update()
    ok = (
        ask.call_count >= 1
        and app.analyzer.dataset is not None
        and len(app.analyzer.dataset) == 18
        and len(app.tree.get_children()) == 18
        and "Строк: 18" in app.status.cget("text")
        and str(ORDERS) in app.file_label.cget("text")
    )
    return (
        f"ask={ask.call_count}, rows={len(app.analyzer.dataset) if app.analyzer.dataset else 0}, "
        f"tree={len(app.tree.get_children())}, status={app.status.cget('text')}",
        ok,
    )


def _columns_filled(app: AnalysisApp):
    headers = list(app.analyzer.dataset.headers)
    ok = all(list(box["values"]) == headers for box in app._column_boxes)
    app.col_a.current(headers.index("price"))
    app.col_b.current(headers.index("quantity"))
    return f"headers={headers}, col_a={app.col_a.get()}, col_b={app.col_b.get()}", ok


def _stats_click(app: AnalysisApp):
    app.show_stats()
    text = app.log.get("1.0", "end")
    ok = "Статистика «price»" in text and "n=18" in text and "среднее=" in text
    return text[text.rfind("Статистика") :][:180].replace("\n", " | "), ok


def _outliers_click(app: AnalysisApp):
    app.show_outliers()
    text = app.log.get("1.0", "end")
    ok = "Выбросы «price»" in text and "выбросов: 3" in text and "18900" in text
    return "выбросов: 3" if "выбросов: 3" in text else text[-120:], ok


def _corr_click(app: AnalysisApp):
    app.show_correlation()
    text = app.log.get("1.0", "end")
    ok = "r(price, quantity)" in text or "r(quantity, price)" in text
    # col_a=price, col_b=quantity → r(price, quantity)
    ok = "r(price, quantity)" in text
    snippet = [line for line in text.splitlines() if line.startswith("r(")]
    return snippet[-1] if snippet else "нет r(...)", ok


def _filter_electronics(app: AnalysisApp):
    app.filter_col.current(list(app.filter_col["values"]).index("category"))
    app.filter_op.current(0)
    app.filter_value.delete(0, "end")
    app.filter_value.insert(0, "Электроника")
    app.apply_filter()
    ok = (
        len(app.analyzer.dataset) == 7
        and len(app.tree.get_children()) == 7
        and "Строк: 7" in app.status.cget("text")
        and len(app.original) == 18
    )
    return f"dataset={len(app.analyzer.dataset)}, tree={len(app.tree.get_children())}, original={len(app.original)}", ok


def _groups_filtered(app: AnalysisApp):
    app.group_by.current(list(app.group_by["values"]).index("region"))
    app.group_value.current(list(app.group_value["values"]).index("price"))
    app.group_func.current(list(app.group_func["values"]).index("sum"))
    app.show_groups()
    text = app.log.get("1.0", "end")
    ok = "Север: sum = 95490" in text and "Запад: sum = 43900" in text
    return "Север=95490, Запад=43900" if ok else text[-200:], ok


def _reset_filter(app: AnalysisApp):
    app.reset_filter()
    ok = (
        len(app.analyzer.dataset) == 18
        and len(app.tree.get_children()) == 18
        and len(app.original) == 18
        and "Фильтр сброшен" in app.log.get("1.0", "end")
    )
    return f"rows={len(app.analyzer.dataset)}, tree={len(app.tree.get_children())}", ok


def _stats_error(app: AnalysisApp, err, dialogs: list[str]):
    before = err.call_count
    rows_before = len(app.analyzer.dataset)
    app.col_a.current(list(app.col_a["values"]).index("region"))
    app.show_stats()
    text = app.log.get("1.0", "end")
    ok = (
        err.call_count == before + 1
        and "не содержит числовых значений" in err.call_args[0][1]
        and "ошибка" in text
        and len(app.analyzer.dataset) == rows_before
    )
    return dialogs[-1] if dialogs else "нет ошибки", ok


def _bad_load(app: AnalysisApp, err):
    before = err.call_count
    label = app.file_label.cget("text")
    rows = len(app.analyzer.dataset)
    app.load_path(str(ROOT / "data" / "lab3" / "no-such.csv"))
    ok = (
        err.call_count == before + 1
        and len(app.analyzer.dataset) == rows
        and app.file_label.cget("text") == label
        and "не найден" in err.call_args[0][1]
    )
    return f"rows={len(app.analyzer.dataset)}, dialog={err.call_args[0][1][:60]}", ok


def _reload_small(app: AnalysisApp):
    path = ROOT / "data" / "lab3" / "two_rows.csv"
    app.load_path(str(path))
    ok = (
        len(app.analyzer.dataset) == 2
        and list(app.analyzer.dataset.headers) == ["a", "b"]
        and len(app.tree.get_children()) == 2
        and "Строк: 2" in app.status.cget("text")
    )
    return f"rows={len(app.analyzer.dataset)}, headers={list(app.analyzer.dataset.headers)}", ok


def _overview_after(app: AnalysisApp):
    app.show_overview()
    text = app.log.get("1.0", "end")
    ok = "Строк: 2" in text and "Столбцы: a, b" in text
    return "Строк: 2; Столбцы: a, b" if ok else text[-160:], ok


def _log_history(app: AnalysisApp):
    text = app.log.get("1.0", "end")
    needed = ["Загружен файл", "Фильтр", "Группировка", "ошибка"]
    missing = [item for item in needed if item not in text]
    return f"missing={missing}, chars={len(text)}", not missing


def save(protocol: Protocol) -> None:
    OUT_DIR.mkdir(exist_ok=True)
    today = date.today().strftime("%d.%m.%Y")
    payload = {
        "date": today,
        "method": "Тестирование десктоп-приложения",
        "passed": sum(1 for row in protocol.rows if row["status"] == "ПРОЙДЕН"),
        "failed": protocol.failed(),
        "cases": protocol.rows,
    }
    (OUT_DIR / "lab6_protocol.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "ПРОТОКОЛ ТЕСТИРОВАНИЯ ДЕСКТОП-ПРИЛОЖЕНИЯ",
        "Приложение: Интерактивный анализ набора данных",
        "Вариант: 13",
        f"Дата: {today}",
        "Платформа: tkinter / Windows",
        f"Всего: {len(protocol.rows)}, пройдено: {payload['passed']}, не пройдено: {payload['failed']}",
        "",
    ]
    for row in protocol.rows:
        lines.extend(
            [
                f"{row['id']} | {row['status']}",
                f"Область: {row['class']}",
                f"Вход: {row['input']}",
                f"Ожидалось: {row['expected']}",
                f"Получено: {row['actual']}",
                "",
            ]
        )
    (OUT_DIR / "lab6_protocol.txt").write_text("\n".join(lines), encoding="utf-8")
    (OUT_DIR / "lab6_trace.txt").write_text("\n".join(protocol.trace) + "\n", encoding="utf-8")


def execute() -> Protocol:
    protocol = run_cases()
    save(protocol)
    return protocol


if __name__ == "__main__":
    result = execute()
    print(f"lab6: {len(result.rows) - result.failed()}/{len(result.rows)} ({OUT_DIR / 'lab6_protocol.txt'})")
    if result.failed():
        for row in result.rows:
            if row["status"] != "ПРОЙДЕН":
                print("FAIL", row["id"], row["actual"])
        raise SystemExit(1)
