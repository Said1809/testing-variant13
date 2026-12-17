"""Оконный интерфейс интерактивного анализа."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from app.analyzer import DataAnalyzer
from app.dataset import Dataset
from app.statistics import fmt


class AnalysisApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Интерактивный анализ набора данных")
        self.root.geometry("1100x700")
        self.root.minsize(980, 640)
        self.analyzer = DataAnalyzer()
        self.original: Dataset | None = None
        self._build()

    def _build(self) -> None:
        top = ttk.Frame(self.root, padding=8)
        top.pack(fill="x")
        ttk.Button(top, text="Открыть CSV", command=self.open_csv).pack(side="left")
        ttk.Button(top, text="Сбросить фильтр", command=self.reset_filter).pack(side="left", padx=6)
        ttk.Button(top, text="Сводка", command=self.show_overview).pack(side="left")
        self.file_label = ttk.Label(top, text="Файл не выбран")
        self.file_label.pack(side="left", padx=12)

        body = ttk.Panedwindow(self.root, orient="horizontal")
        body.pack(fill="both", expand=True, padx=8, pady=4)

        left = ttk.Frame(body, padding=4)
        right = ttk.Frame(body, padding=4)
        body.add(left, weight=3)
        body.add(right, weight=2)

        self.tree = ttk.Treeview(left, show="headings")
        scroll_y = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        scroll_x = ttk.Scrollbar(left, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")
        left.rowconfigure(0, weight=1)
        left.columnconfigure(0, weight=1)
        self.status = ttk.Label(left, text="Строк: 0")
        self.status.grid(row=2, column=0, sticky="w", pady=4)

        self.col_a = self._column_box(right, "Столбец")
        ttk.Button(right, text="Статистика столбца", command=self.show_stats).pack(fill="x", pady=2)
        ttk.Button(right, text="Выбросы (1.5·IQR)", command=self.show_outliers).pack(fill="x", pady=2)

        self.col_b = self._column_box(right, "Второй столбец (корреляция)")
        ttk.Button(right, text="Корреляция Пирсона", command=self.show_correlation).pack(fill="x", pady=2)

        ttk.Separator(right).pack(fill="x", pady=8)
        ttk.Label(right, text="Фильтр текущего набора").pack(anchor="w")
        self.filter_col = self._column_box(right, "Столбец фильтра")
        self.filter_op = ttk.Combobox(
            right,
            state="readonly",
            values=("=", "!=", ">", "<", ">=", "<=", "содержит"),
        )
        self.filter_op.current(0)
        self.filter_op.pack(fill="x", pady=2)
        self.filter_value = ttk.Entry(right)
        self.filter_value.pack(fill="x", pady=2)
        ttk.Button(right, text="Применить фильтр", command=self.apply_filter).pack(fill="x", pady=2)

        ttk.Separator(right).pack(fill="x", pady=8)
        ttk.Label(right, text="Группировка").pack(anchor="w")
        self.group_by = self._column_box(right, "Группировать по")
        self.group_value = self._column_box(right, "Считать по столбцу")
        self.group_func = ttk.Combobox(
            right, state="readonly", values=("count", "sum", "mean", "min", "max")
        )
        self.group_func.current(0)
        self.group_func.pack(fill="x", pady=2)
        ttk.Button(right, text="Посчитать группы", command=self.show_groups).pack(fill="x", pady=2)

        log_frame = ttk.LabelFrame(self.root, text="Результат", padding=4)
        log_frame.pack(fill="both", expand=False, padx=8, pady=8)
        self.log = tk.Text(log_frame, height=10, wrap="word")
        self.log.pack(fill="both", expand=True)

        self._column_boxes = (
            self.col_a,
            self.col_b,
            self.filter_col,
            self.group_by,
            self.group_value,
        )

    def _column_box(self, parent: ttk.Frame, caption: str) -> ttk.Combobox:
        ttk.Label(parent, text=caption).pack(anchor="w", pady=(4, 0))
        box = ttk.Combobox(parent, state="readonly")
        box.pack(fill="x")
        return box

    def open_csv(self) -> None:
        path = filedialog.askopenfilename(
            title="Выберите CSV",
            filetypes=(("CSV", "*.csv"), ("Все файлы", "*.*")),
        )
        if not path:
            return
        self.load_path(path)

    def load_path(self, path: str) -> None:
        try:
            dataset = self.analyzer.load(path)
        except ValueError as exc:
            messagebox.showerror("Ошибка загрузки", str(exc))
            return
        self.original = dataset.copy()
        self.file_label.config(text=path)
        self._fill_columns(dataset.headers)
        self._show_table(dataset)
        self._write(f"Загружен файл. Строк: {len(dataset)}. Столбцы: {', '.join(dataset.headers)}")

    def reset_filter(self) -> None:
        if self.original is None:
            self._warn_empty()
            return
        self.analyzer.dataset = self.original.copy()
        self._show_table(self.analyzer.dataset)
        self._write("Фильтр сброшен, показан исходный набор.")

    def show_overview(self) -> None:
        self._run("Сводка", lambda: self.analyzer.overview())

    def show_stats(self) -> None:
        column = self.col_a.get()
        self._run(f"Статистика «{column}»", lambda: self.analyzer.describe_column(column).as_text())

    def show_outliers(self) -> None:
        column = self.col_a.get()
        self._run(f"Выбросы «{column}»", lambda: self.analyzer.find_outliers(column).as_text())

    def show_correlation(self) -> None:
        left, right = self.col_a.get(), self.col_b.get()

        def action() -> str:
            value = self.analyzer.correlate(left, right)
            return f"r({left}, {right}) = {fmt(value)}"

        self._run("Корреляция", action)

    def apply_filter(self) -> None:
        column = self.filter_col.get()
        operator = self.filter_op.get()
        raw = self.filter_value.get()

        def action() -> str:
            filtered = self.analyzer.filter_rows(column, operator, raw)
            self.analyzer.dataset = filtered
            self._show_table(filtered)
            return f"Условие: {column} {operator} {raw}. Осталось строк: {len(filtered)}"

        self._run("Фильтр", action)

    def show_groups(self) -> None:
        group_col = self.group_by.get()
        value_col = self.group_value.get()
        func = self.group_func.get()

        def action() -> str:
            rows = self.analyzer.aggregate(group_col, value_col, func)
            return self.analyzer.format_groups(rows)

        self._run(f"Группировка {func}", action)

    def _run(self, title: str, action) -> None:
        if self.analyzer.dataset is None:
            self._warn_empty()
            return
        try:
            text = action()
        except ValueError as exc:
            messagebox.showerror(title, str(exc))
            self._write(f"{title}: ошибка — {exc}")
            return
        self._write(f"{title}\n{text}")

    def _warn_empty(self) -> None:
        messagebox.showinfo("Нет данных", "Сначала откройте CSV-файл.")

    def _fill_columns(self, headers: list[str]) -> None:
        for box in self._column_boxes:
            box["values"] = headers
            if headers:
                box.current(0)
        if len(headers) > 1:
            self.col_b.current(1)
            self.group_value.current(1)

    def _show_table(self, dataset: Dataset) -> None:
        self.tree.delete(*self.tree.get_children())
        self.tree["columns"] = dataset.headers
        for header in dataset.headers:
            self.tree.heading(header, text=header)
            self.tree.column(header, width=120, anchor="center", stretch=True)
        shown = dataset.rows[:200]
        for row in shown:
            self.tree.insert("", "end", values=[row[header] for header in dataset.headers])
        suffix = ""
        if len(dataset) > 200:
            suffix = " (в таблице первые 200)"
        self.status.config(text=f"Строк: {len(dataset)}{suffix}")

    def _write(self, text: str) -> None:
        self.log.insert("end", text + "\n\n")
        self.log.see("end")


def main() -> None:
    root = tk.Tk()
    AnalysisApp(root)
    root.mainloop()
