from __future__ import annotations

from datetime import datetime, timezone

from land_normalizer.models.raw_record import RawRecord
from land_normalizer.resolvers.base import ResolverContext
from land_normalizer.resolvers.giay_chung_nhan import GiayChungNhansResolver


def _ctx(attempts: list[RawRecord]) -> ResolverContext:
    return ResolverContext(attempts=attempts, processed_at=datetime.now(timezone.utc))


def _record(so_hieu: str, ngay_cap: str | None = None, **kwargs) -> RawRecord:
    """so_hieu la gia tri dung lam so_gcn - day la nguon chinh cho SoHieuGiayChungNhan
    tu 2026-08-03 (xem docstring dau giay_chung_nhan.py)."""
    return RawRecord(so_gcn=so_hieu, ai_gcn_ngay_cap=ngay_cap, **kwargs)


def test_missing_when_no_identity_available() -> None:
    """Truong hop gan nhu khong xay ra thuc te (so_gcn la field bat buoc) nhung
    van can xu ly dung khi ca so_gcn lan OCR deu rong."""
    result = GiayChungNhansResolver().resolve(_ctx([RawRecord(so_gcn="")]))

    assert result.value is None


def test_uses_so_gcn_when_ocr_so_phat_hanh_is_empty() -> None:
    """Hoi quy dung: GCN co so_gcn nhung ai_gcn_so_phat_hanh (OCR) rong hoan
    toan - tung bi bao 'khong xac dinh duoc' truoc khi doi nguon sang so_gcn."""
    result = GiayChungNhansResolver().resolve(
        _ctx([_record("123456789012345", "01/01/2010", ai_gcn_so_phat_hanh=None)])
    )

    info = result.value[0].GiayChungNhan
    assert info.SoHieuGiayChungNhan == "123456789012345"
    assert info.TenLoaiGiayChungNhan == "Giấy chứng nhận QSHNƠ & QSDĐƠ theo Nghị định 90/NĐ-CP"


def test_notes_mismatch_with_ocr_but_still_uses_so_gcn() -> None:
    """so_gcn va ai_gcn_so_phat_hanh khac nhau (thuc te gap ~37% dong co ca 2
    trong 1 file test that) - van dung so_gcn, nhung ghi lai gia tri OCR khac
    biet trong note de con nguoi review."""
    result = GiayChungNhansResolver().resolve(
        _ctx([_record("AB759930", ai_gcn_so_phat_hanh="SCAB769930")])
    )

    info = result.value[0].GiayChungNhan
    assert info.SoHieuGiayChungNhan == "AB759930"
    assert result.note is not None
    assert "SCAB769930" in result.note


def test_classifies_luat_1993_one_letter_six_digits() -> None:
    result = GiayChungNhansResolver().resolve(_ctx([_record("B123456")]))

    info = result.value[0].GiayChungNhan
    assert info.TenLoaiGiayChungNhan == "Giấy chứng nhận QSDĐ theo Luật Đất Đai 1993"
    assert info.LoaiGiayChungNhanId is None
    assert info.SoHieuGiayChungNhan == "B123456"


def test_classifies_luat_2003_starts_with_a() -> None:
    result = GiayChungNhansResolver().resolve(_ctx([_record("AC 444268")]))

    info = result.value[0].GiayChungNhan
    assert info.TenLoaiGiayChungNhan == "Giấy chứng nhận QSDĐ theo Luật Đất Đai 2003"


def test_classifies_nd88_two_letter_not_a_before_cutoff() -> None:
    """BC 235313 thuc te trong 00004.xlsx, ngay cap 23/06/2010 (truoc 01/07/2014)."""
    result = GiayChungNhansResolver().resolve(_ctx([_record("BC 235313", "23/06/2010")]))

    info = result.value[0].GiayChungNhan
    assert info.TenLoaiGiayChungNhan == "Giấy chứng nhận QSDĐƠ & QSHNƠ và TSKGLVĐ theo Nghị định 88/NĐ-CP"


def test_classifies_nd43_two_letter_not_a_after_cutoff() -> None:
    result = GiayChungNhansResolver().resolve(_ctx([_record("BC 235313", "01/08/2015")]))

    info = result.value[0].GiayChungNhan
    assert info.TenLoaiGiayChungNhan == "Giấy chứng nhận QSDĐƠ & QSHNƠ và TSKGLVĐ theo Nghị định 43/NĐ-CP"


def test_classifies_nd60_eleven_digits_before_cutoff() -> None:
    result = GiayChungNhansResolver().resolve(_ctx([_record("12345678901", "01/01/2000")]))

    info = result.value[0].GiayChungNhan
    assert info.TenLoaiGiayChungNhan == "Giấy chứng nhận QSHNƠ & QSDĐƠ theo Nghị định 60/NĐ-CP"


def test_classifies_nd90_fifteen_digits_after_cutoff() -> None:
    result = GiayChungNhansResolver().resolve(_ctx([_record("123456789012345", "01/01/2010")]))

    info = result.value[0].GiayChungNhan
    assert info.LoaiGiayChungNhanId == 4
    assert info.MaLoaiGiayChungNhan == "GCN QSD NHÀ Ở VÀ QSD ĐẤT Ở 90"
    assert info.TenLoaiGiayChungNhan == "Giấy chứng nhận QSHNƠ & QSDĐƠ theo Nghị định 90/NĐ-CP"


def test_unclassified_when_digit_count_unknown_and_date_missing() -> None:
    """11 chu so nhung khong co ngay cap -> khong the phan biet ND60 hay khong -
    khong doan, de trong."""
    result = GiayChungNhansResolver().resolve(_ctx([_record("12345678901")]))

    info = result.value[0].GiayChungNhan
    assert info.TenLoaiGiayChungNhan is None
    assert result.confidence == 0.5


def test_so_vao_so_and_ngay_vao_so_mapped_from_ocr() -> None:
    record = _record("B123456", "15/08/2000", ai_gcn_so_vao_so="13079 2000")

    result = GiayChungNhansResolver().resolve(_ctx([record]))

    info = result.value[0].GiayChungNhan
    assert info.SoVaoSo == "13079 2000"
    assert info.NgayVaoSoISO8601 == "2000-08-15"


def test_scans_across_multiple_attempts_for_each_field_independently() -> None:
    """Dung tinh than ADR-002: so_vao_so chi co o attempt 0, ngay_cap co o ca 2 -
    moi field tu quyet dinh lay tu attempt nao."""
    attempt_1 = _record("B123456", ngay_cap="15/08/2000", ai_gcn_so_vao_so="13079 2000")
    attempt_2 = _record("B123456", ngay_cap="15/08/2000")  # thieu so_vao_so

    result = GiayChungNhansResolver().resolve(_ctx([attempt_1, attempt_2]))

    assert result.value[0].GiayChungNhan.SoVaoSo == "13079 2000"
