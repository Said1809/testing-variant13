"""Каталог интеграционных случаев лабораторной 3 запускается из pytest."""

from lab3_functional import run_cases


def test_integration_catalog_passes():
    protocol = run_cases()
    failed = [row["id"] for row in protocol.rows if row["status"] != "ПРОЙДЕН"]
    assert failed == []
    assert [row["id"] for row in protocol.rows] == [f"INT-{number:02d}" for number in range(1, 16)]
