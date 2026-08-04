from __future__ import annotations

from datetime import datetime, timezone

from land_normalizer.models.raw_record import ParcelThucDia, RawRecord
from land_normalizer.resolvers.base import ResolverContext
from land_normalizer.resolvers.don_dang_ky import NgayDangKyResolver, XaIdResolver


def _ctx(attempts: list[RawRecord], when: datetime | None = None) -> ResolverContext:
    return ResolverContext(attempts=attempts, processed_at=when or datetime.now(timezone.utc))


def test_xa_id_resolved_from_parcels_json() -> None:
    record = RawRecord(
        so_gcn="10101070103",
        parcels_json=[ParcelThucDia(ma_xa="00004", so_to=22, so_thua=93)],
    )

    result = XaIdResolver().resolve(_ctx([record]))

    assert result.value == "00004"
    assert result.confidence == 1.0
    assert result.source == "attempts[0].parcels_json[0].ma_xa"


def test_xa_id_missing_when_no_parcels_in_any_attempt() -> None:
    record = RawRecord(so_gcn="10101070103", parcels_json=[])

    result = XaIdResolver().resolve(_ctx([record]))

    assert result.value is None
    assert result.confidence == 0.0


def test_xa_id_falls_back_to_second_attempt_without_losing_first_attempt_data() -> None:
    """Attempt dau (OCR lan 1) khong co parcels_json, attempt sau (OCR lan 2) co.
    Neu pipeline gom som va chi giu 1 attempt "dai dien", truong hop nguoc lai
    (attempt dau co du lieu dung, attempt sau lai rong) se bi mat du lieu - day chinh
    la ly do ResolverContext mang ca danh sach attempts thay vi 1 ban ghi da chon."""
    attempt_1 = RawRecord(so_gcn="10101070103", parcels_json=[])
    attempt_2 = RawRecord(
        so_gcn="10101070103",
        parcels_json=[ParcelThucDia(ma_xa="00004", so_to=22, so_thua=93)],
    )

    result = XaIdResolver().resolve(_ctx([attempt_1, attempt_2]))

    assert result.value == "00004"
    assert result.source == "attempts[1].parcels_json[0].ma_xa"


def test_ngay_dang_ky_uses_processed_at() -> None:
    record = RawRecord(so_gcn="10101070103")
    when = datetime(2026, 7, 31, tzinfo=timezone.utc)

    result = NgayDangKyResolver().resolve(_ctx([record], when))

    assert result.value == "2026-07-31"
