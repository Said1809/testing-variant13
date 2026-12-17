"""Пороги нефункционального тестирования лабораторной 4."""

from lab4_nonfunctional import run_cases


def test_nonfunctional_catalog_passes():
    protocol = run_cases()
    failed = [row["id"] for row in protocol.rows if row["status"] != "ПРОЙДЕН"]
    assert failed == []
    assert len(protocol.rows) == 13
