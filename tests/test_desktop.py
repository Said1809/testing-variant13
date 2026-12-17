"""Тесты десктоп-интерфейса. Лабораторная работа 6."""

from lab6_desktop import run_cases


def test_desktop_catalog_passes():
    protocol = run_cases()
    failed = [row["id"] for row in protocol.rows if row["status"] != "ПРОЙДЕН"]
    assert failed == []
    assert [row["id"] for row in protocol.rows] == [f"UI-{n:02d}" for n in range(1, 16)]
