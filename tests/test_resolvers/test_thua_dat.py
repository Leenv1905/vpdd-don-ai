from __future__ import annotations

from datetime import datetime, timezone

from land_normalizer.models.raw_record import AiMucDichSuDungItem, AiThuaDatItem, ParcelThucDia, RawRecord
from land_normalizer.resolvers.base import ResolverContext
from land_normalizer.resolvers.thua_dat import ThuaDatsResolver


def _ctx(attempts: list[RawRecord]) -> ResolverContext:
    return ResolverContext(attempts=attempts, processed_at=datetime.now(timezone.utc))


def test_uses_parcels_json_for_identity_and_ocr_for_dien_tich() -> None:
    """Quy tac: dia chi/so to/so thua tu du lieu nguoi dung, dien tich tu OCR."""
    record = RawRecord(
        so_gcn="X",
        parcels_json=[
            ParcelThucDia(
                ma_xa="00004", so_to=22, so_thua=93, ma_thua_dat="w7er8rr74yc6",
                dia_chi_chi_tiet="Số 20 phố Ngũ Xã",
            )
        ],
        ai_thua_dat=[AiThuaDatItem(dien_tich=57)],
    )

    result = ThuaDatsResolver().resolve(_ctx([record]))

    assert len(result.value) == 1
    thua_dat = result.value[0]
    assert thua_dat.Id == "w7er8rr74yc6"
    assert thua_dat.XaId == "00004"
    assert thua_dat.SoHieuToBanDo == 22
    assert thua_dat.SoThuTuThua == 93
    assert thua_dat.DiaChi == "Số 20 phố Ngũ Xã"
    assert thua_dat.DienTich == 57


def test_missing_when_no_parcels_json() -> None:
    """Khong co du lieu nguoi dung nhap -> khong doan thua dat tu OCR."""
    record = RawRecord(so_gcn="X", ai_thua_dat=[AiThuaDatItem(dien_tich=57)])

    result = ThuaDatsResolver().resolve(_ctx([record]))

    assert result.value is None


def test_dedups_duplicate_parcel_entries_for_same_thua_dat() -> None:
    """Dung tinh huong that trong 00004.xlsx: 2 ban ghi parcels_json cung
    ma_thua_dat (khac nhau chi o so_thu_tu_gcn) -> chi 1 ThuaDat."""
    record = RawRecord(
        so_gcn="X",
        parcels_json=[
            ParcelThucDia(ma_xa="00004", so_to=49, so_thua=20, ma_thua_dat="abc", so_thu_tu_gcn="1"),
            ParcelThucDia(ma_xa="00004", so_to=49, so_thua=20, ma_thua_dat="abc", so_thu_tu_gcn="2"),
        ],
    )

    result = ThuaDatsResolver().resolve(_ctx([record]))

    assert len(result.value) == 1


def test_no_ocr_still_fills_user_entered_fields() -> None:
    record = RawRecord(
        so_gcn="X",
        parcels_json=[ParcelThucDia(ma_xa="00004", so_to=1, so_thua=2, ma_thua_dat="abc", dia_chi_chi_tiet="Dia chi")],
        ai_thua_dat=[],
    )

    result = ThuaDatsResolver().resolve(_ctx([record]))

    thua_dat = result.value[0]
    assert thua_dat.DiaChi == "Dia chi"
    assert thua_dat.DienTich is None
    assert thua_dat.DaMucDichs == []
    assert result.confidence == 0.5


def test_da_muc_dich_maps_lau_dai_text_to_bool() -> None:
    record = RawRecord(
        so_gcn="X",
        parcels_json=[ParcelThucDia(ma_xa="00004", so_to=1, so_thua=2, ma_thua_dat="abc")],
        ai_thua_dat=[
            AiThuaDatItem(
                dien_tich=100,
                muc_dich_su_dung=[
                    AiMucDichSuDungItem(
                        loai_muc_dich="Đất ở",
                        dien_tich=100,
                        su_dung_chung=False,
                        thoi_han_su_dung="Lâu dài",
                        nguon_goc_chi_tiet="Được giao",
                    )
                ],
            )
        ],
    )

    result = ThuaDatsResolver().resolve(_ctx([record]))

    da_muc_dich = result.value[0].DaMucDichs[0]
    assert da_muc_dich.ThoiHanSuDungLauDai is True
    assert da_muc_dich.ThoiHanSuDung is None
    assert da_muc_dich.KyHieuMucDich == "Đất ở"
    assert da_muc_dich.NguonGocChiTiet == "Được giao"
    assert da_muc_dich.SoHieuToBanDo == 1
    assert da_muc_dich.SoThuTuThua == 2


def test_da_muc_dich_keeps_finite_term_text() -> None:
    record = RawRecord(
        so_gcn="X",
        parcels_json=[ParcelThucDia(ma_xa="00004", so_to=1, so_thua=2, ma_thua_dat="abc")],
        ai_thua_dat=[
            AiThuaDatItem(
                muc_dich_su_dung=[AiMucDichSuDungItem(thoi_han_su_dung="50 năm")],
            )
        ],
    )

    result = ThuaDatsResolver().resolve(_ctx([record]))

    da_muc_dich = result.value[0].DaMucDichs[0]
    assert da_muc_dich.ThoiHanSuDungLauDai is False
    assert da_muc_dich.ThoiHanSuDung == "50 năm"


def test_su_dung_chung_accepts_empty_string_from_messy_ocr() -> None:
    """Hoi quy: OCR tra ve "Sử dụng chung": "" (chuoi rong) thay vi bool that o
    du lieu ngoai 00004.xlsx, tung lam RawRecord.model_validate raise loi va sap
    ca file (khong chi 1 dong). AiMucDichSuDungItem.su_dung_chung phai chap nhan
    duoc gia tri nay (khong raise) va resolver phai coi la False, khong doan True."""
    record = RawRecord(
        so_gcn="X",
        parcels_json=[ParcelThucDia(ma_xa="00004", so_to=1, so_thua=2, ma_thua_dat="abc")],
        ai_thua_dat=[
            AiThuaDatItem(muc_dich_su_dung=[AiMucDichSuDungItem(su_dung_chung="")])
        ],
    )

    result = ThuaDatsResolver().resolve(_ctx([record]))

    assert result.value[0].DaMucDichs[0].SuDungChung is False


def test_su_dung_chung_string_false_is_not_python_truthy_bug() -> None:
    """Python `bool("false")` la True (chuoi khong rong) - phai dung to_bool de
    tranh loi nay, khong duoc goi bool() truc tiep tren gia tri OCR."""
    record = RawRecord(
        so_gcn="X",
        parcels_json=[ParcelThucDia(ma_xa="00004", so_to=1, so_thua=2, ma_thua_dat="abc")],
        ai_thua_dat=[
            AiThuaDatItem(muc_dich_su_dung=[AiMucDichSuDungItem(su_dung_chung="false")])
        ],
    )

    result = ThuaDatsResolver().resolve(_ctx([record]))

    assert result.value[0].DaMucDichs[0].SuDungChung is False


def test_scans_across_multiple_attempts() -> None:
    attempt_1 = RawRecord(so_gcn="X", parcels_json=[])
    attempt_2 = RawRecord(
        so_gcn="X",
        parcels_json=[ParcelThucDia(ma_xa="00004", so_to=1, so_thua=2, ma_thua_dat="abc")],
    )

    result = ThuaDatsResolver().resolve(_ctx([attempt_1, attempt_2]))

    assert result.value is not None
    assert result.value[0].Id == "abc"
