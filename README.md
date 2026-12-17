# Лабораторные работы по тестированию ПО (Вариант 13)

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![pytest](https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white)
![Tkinter](https://img.shields.io/badge/GUI-Tkinter-FFD43B?logo=python&logoColor=black)
![CSV](https://img.shields.io/badge/data-CSV-2E8B57)

**Дисциплина:** «Тестирование и отладка программного обеспечения»  
**Вуз:** СКФУ, Институт перспективной инженерии  
**Группа:** ПИЖ-б-о-23-2(2)  
**Выполнил:** Саид Хаджимухаметов

---

## О проекте

В основе всех лабораторных работ — приложение **«Интерактивный анализ набора данных»** (вариант 13). Оно загружает таблицу из CSV-файла (учебный набор заказов `data/orders.csv`) и позволяет:

- получить описательную статистику числового столбца (количество значений, пропуски, минимум, максимум, среднее, медиана, СКО, квартили);
- отфильтровать строки по значению столбца;
- сгруппировать данные и посчитать агрегаты (`sum`, `mean`, `count` и др.);
- вычислить коэффициент корреляции Пирсона между двумя столбцами;
- найти выбросы по правилу 1.5·IQR.

У приложения два интерфейса: **консольный** контрольный пример и **графический** на Tkinter.

### Модули приложения (`app/`)

| Модуль | Назначение |
| --- | --- |
| `analyzer.py` | Фасад `DataAnalyzer` — единая точка входа для интерфейсов и тестов |
| `dataset.py` | Загрузка и хранение табличного набора данных из CSV |
| `numbers.py` | Разбор чисел из ячеек CSV |
| `statistics.py` | Описательная статистика числового ряда |
| `queries.py` | Фильтрация, группировка, корреляция и поиск выбросов |
| `console.py` | Консольный контрольный пример |
| `gui.py` | Оконный интерфейс `AnalysisApp` на Tkinter |

<p align="center">
  <img src="diagrams/class_diagram.png" alt="Диаграмма классов" width="80%">
</p>

<p align="center">
  <img src="screens/gui_orders.png" alt="Графический интерфейс приложения" width="80%">
</p>

---

## Лабораторные работы

| № | Тема | Скрипты и тесты | Протоколы | Отчёт |
| :-: | --- | --- | --- | --- |
| 1 | Тестирование методом «чёрного ящика» | `lab1_blackbox.py` | `protocol/lab1_protocol.txt`, `protocol/lab1_protocol.json` | [Отчет_ЛР1_Черный_ящик.docx](reports/Отчет_ЛР1_Черный_ящик.docx) |
| 2 | Ручное и автоматизированное тестирование | `tests/test_automated.py` | `protocol/pytest.txt` | [Отчет_ЛР2_Автотесты.docx](reports/Отчет_ЛР2_Автотесты.docx) |
| 3 | Интеграционное функциональное тестирование | `lab3_functional.py`, `tests/test_lab3.py` | `protocol/lab3_protocol.txt`, `protocol/lab3_defects.txt`, `protocol/lab3_gui.txt` | [Отчет_ЛР3_Функциональное.docx](reports/Отчет_ЛР3_Функциональное.docx) |
| 4 | Нефункциональное тестирование | `lab4_nonfunctional.py`, `tests/test_lab4.py` | `protocol/lab4_protocol.txt`, `protocol/lab4_defects.txt` | [Отчет_ЛР4_Нефункциональное.docx](reports/Отчет_ЛР4_Нефункциональное.docx) |
| 5 | Unit-тестирование | `lab5_unit.py`, `tests/test_units.py` | `protocol/lab5_protocol.txt`, `protocol/lab5_pytest.txt` | [Отчет_ЛР5_Unit.docx](reports/Отчет_ЛР5_Unit.docx) |
| 6 | Тестирование десктоп-приложения | `lab6_desktop.py`, `tests/test_desktop.py` | `protocol/lab6_protocol.txt`, `protocol/lab6_trace.txt` | [Отчет_ЛР6_Десктоп.docx](reports/Отчет_ЛР6_Десктоп.docx) |

---

## Структура проекта

```text
Тестирование_вар13/
├── app/                     # исходный код приложения
│   ├── analyzer.py          # фасад DataAnalyzer
│   ├── console.py           # консольный интерфейс
│   ├── dataset.py           # загрузка CSV
│   ├── gui.py               # графический интерфейс (Tkinter)
│   ├── numbers.py           # разбор чисел
│   ├── queries.py           # фильтр, группировка, корреляция, выбросы
│   ├── statistics.py        # описательная статистика
│   ├── __init__.py
│   └── __main__.py          # запуск GUI: python -m app
├── data/                    # тестовые данные
│   ├── orders.csv           # учебный набор заказов
│   ├── lab3/                # наборы для лабораторной 3
│   └── lab4/                # наборы для нагрузочного тестирования (ЛР4)
├── diagrams/
│   └── class_diagram.png    # диаграмма классов
├── protocol/                # протоколы тестирования и журналы
├── reports/                 # отчёты по лабораторным работам 1–6 (.docx)
├── screens/                 # скриншоты интерфейса и прогонов тестов
├── tests/                   # автотесты pytest
│   ├── test_automated.py    # ЛР2
│   ├── test_lab3.py         # ЛР3
│   ├── test_lab4.py         # ЛР4
│   ├── test_units.py        # ЛР5
│   └── test_desktop.py      # ЛР6
├── lab1_blackbox.py         # ЛР1: тестирование «чёрного ящика»
├── lab3_functional.py       # ЛР3: функциональное тестирование
├── lab4_nonfunctional.py    # ЛР4: нефункциональное тестирование
├── lab5_unit.py             # ЛР5: unit-тестирование
├── lab6_desktop.py          # ЛР6: тестирование десктоп-приложения
├── pytest.ini               # настройки pytest
├── requirements.txt         # зависимости
└── README.md
```

---

## Установка

Требуется Python 3.10 или новее (Tkinter входит в стандартную поставку Python для Windows).

```bash
git clone https://github.com/Said1809/testing-variant13.git
cd testing-variant13
python -m pip install -r requirements.txt
```

## Запуск приложения

Графический интерфейс:

```bash
python -m app
```

Консольный контрольный пример (файл данных `data/orders.csv`):

```bash
python -m app.console
```

## Запуск тестов

Все автотесты pytest:

```bash
python -m pytest -v
```

Скрипты лабораторных работ (формируют протоколы в `protocol/`):

```bash
python lab1_blackbox.py
python -m pytest -v
python lab3_functional.py
python lab4_nonfunctional.py
python lab5_unit.py
python lab6_desktop.py
```
