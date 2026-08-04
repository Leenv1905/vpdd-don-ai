from __future__ import annotations

from datetime import datetime, timezone

from land_normalizer.models.raw_record import AiTaiSanItem, RawRecord
from land_normalizer.resolvers.base import ResolverContext
from land_normalizer.resolvers.nha import NhasResolver


def _ctx(attempts: list[RawRecord]) -> ResolverContext:
    return ResolverContext(attempts=attempts, processed_at=datetime.now(timezone.utc))


def test_maps_ai_tai_san_fields_directly() -> None:
    record = RawRecord(
        so_gcn="X",
        ai_tai_san=[
            AiTaiSanItem(so_tang="02", dien_tich_san=77.2, dien_tich_xay_dung=51.7)
        ],
    )

    result = NhasResolver().resolve(_ctx([record]))

    assert len(result.value) == 1
    nha = result.value[0]
    assert nha.SoTang == "02"
    assert nha.DienTichSan == 77.2
    assert nha.DienTichXayDung == 51.7
    # Khong co nguon -> phai la None, khong doan
    assert nha.SoNha is None
    assert nha.LoaiTaiSanNhaId is None
    assert nha.LoaiCapNhaId is None
    assert nha.DienTichSuDung is None
    assert nha.DienTichSoHuuChung is None
    assert nha.DienTichSoHuuRieng is None
    assert nha.NamXayDung is None
    assert nha.NamHoanThanh is None


def test_so_tang_keeps_leading_zero_format() -> None:
    record = RawRecord(so_gcn="X", ai_tai_san=[AiTaiSanItem(so_tang="02")])

    result = NhasResolver().resolve(_ctx([record]))

    assert result.value[0].SoTang == "02"


def test_so_tang_coerces_numeric_ocr_value_to_string() -> None:
    """OCR doi khi tra ve so tang dang so (vd 4) thay vi chuoi."""
    record = RawRecord(so_gcn="X", ai_tai_san=[AiTaiSanItem(so_tang=4)])

    result = NhasResolver().resolve(_ctx([record]))

    assert result.value[0].SoTang == "4"


def test_missing_when_no_ai_tai_san() -> None:
    record = RawRecord(so_gcn="X", ai_tai_san=[])

    result = NhasResolver().resolve(_ctx([record]))

    assert result.value is None


def test_multiple_ai_tai_san_items_produce_multiple_nhas() -> None:
    record = RawRecord(
        so_gcn="X",
        ai_tai_san=[AiTaiSanItem(so_tang="1"), AiTaiSanItem(so_tang="2")],
    )

    result = NhasResolver().resolve(_ctx([record]))

    assert len(result.value) == 2


def test_scans_across_multiple_attempts() -> None:
    attempt_1 = RawRecord(so_gcn="X", ai_tai_san=[])
    attempt_2 = RawRecord(so_gcn="X", ai_tai_san=[AiTaiSanItem(so_tang="02")])

    result = NhasResolver().resolve(_ctx([attempt_1, attempt_2]))

    assert result.value is not None
    assert result.value[0].SoTang == "02"
