from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook

from land_normalizer.ingestion.excel_source import ExcelSourceAdapter


def test_parses_known_gcn_row(sample_xlsx_path: Path) -> None:
    records = list(ExcelSourceAdapter(sample_xlsx_path).iter_records())
    matches = [r for r in records if r.so_gcn == "10101070103"]

    assert len(matches) >= 1  # so_gcn nay xuat hien 2 lan trong file mau (dong 4 va 5)

    record = matches[0]
    assert record.parcels_json
    assert record.parcels_json[0].ma_xa == "00004"
    assert record.parcels_json[0].so_thua == 93
    assert record.ai_thua_dat
    assert record.ai_thua_dat[0].dien_tich == 57


def test_skips_blank_rows(sample_xlsx_path: Path) -> None:
    records = list(ExcelSourceAdapter(sample_xlsx_path).iter_records())
    assert all(r.so_gcn for r in records)


def test_skips_row_that_fails_raw_record_validation_without_crashing_rest(
    tmp_path: Path,
) -> None:
    """Hoi quy: du lieu OCR ben ngoai 00004.xlsx co the vi pham RawRecord (vd
    "ai_chu_su_dung" la list chuoi thay vi list dict). 1 dong loi khong duoc phep
    lam mat ca cac dong hop le khac trong file - chi bo qua dong do (log warning)."""
    wb = Workbook()
    ws = wb.active
    ws.append(["so_gcn", "ai_chu_su_dung"])  # hang 1: nhan hien thi (bo qua)
    ws.append(["so_gcn", "ai_chu_su_dung"])  # hang 2: ten key that
    ws.append(["GOOD", "[]"])
    ws.append(["BAD", '["không phải dict"]'])  # vi pham AiChuSuDungItem
    path = tmp_path / "messy.xlsx"
    wb.save(path)

    records = list(ExcelSourceAdapter(path).iter_records())

    assert [r.so_gcn for r in records] == ["GOOD"]
