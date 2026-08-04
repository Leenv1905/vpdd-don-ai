from __future__ import annotations

from datetime import datetime, timezone

from land_normalizer.models.raw_record import AiChuSuDungItem, ChuSuDungThucDia, RawRecord
from land_normalizer.resolvers.base import ResolverContext
from land_normalizer.resolvers.chu_su_dung import (
    LOAI_DOI_TUONG_CA_NHAN,
    LOAI_DOI_TUONG_VO_CHONG,
    CaNhanResolver,
    ChuSuDungSoHuusResolver,
    VoChongResolver,
)


def _ctx(attempts: list[RawRecord]) -> ResolverContext:
    return ResolverContext(attempts=attempts, processed_at=datetime.now(timezone.utc))


def _vo_chong_item(ten_chu: str, **kwargs) -> AiChuSuDungItem:
    return AiChuSuDungItem(ten_chu=ten_chu, loai_doi_tuong="Vợ chồng", **kwargs)


def test_prefers_chu_cuoi_when_exactly_two_people() -> None:
    """Quy tac 1: OCR chu cuoi duoc uu tien hon GCN goc khi co du 2 nguoi."""
    record = RawRecord(
        so_gcn="X",
        ai_chu_su_dung=[
            _vo_chong_item("Nguyen Van A", so_giay_to="010000001", loai_giay_to="Chứng minh nhân dân"),
            _vo_chong_item("Tran Thi B", so_giay_to="010000002", loai_giay_to="Chứng minh nhân dân"),
        ],
        ai_chu_cuoi=[
            AiChuSuDungItem(ten_chu="Nguyen Van A", so_giay_to="099000001", loai_giay_to="Căn cước công dân"),
            AiChuSuDungItem(ten_chu="Tran Thi B", so_giay_to="099000002", loai_giay_to="Căn cước công dân"),
        ],
    )

    result = VoChongResolver().resolve(_ctx([record]))

    assert result.confidence == 0.9
    entry = result.value[0]
    assert entry.LoaiDoiTuong == LOAI_DOI_TUONG_VO_CHONG
    assert entry.DataVoChong.NguoiThuNhat.HoTen == "Nguyen Van A"
    assert entry.DataVoChong.NguoiThuNhat.SoGiayTo == "099000001"
    assert entry.DataVoChong.NguoiThuNhat.LoaiGiayTo == "CCCD"
    assert entry.DataVoChong.NguoiThuHai.HoTen == "Tran Thi B"
    # Id cua wrapper va DataVoChong phai trung nhau (dung cau truc payload mau)
    assert entry.Id == entry.DataVoChong.Id


def test_falls_back_to_ai_chu_su_dung_when_chu_cuoi_missing() -> None:
    record = RawRecord(
        so_gcn="X",
        ai_chu_su_dung=[
            _vo_chong_item("Nguyen Van A", so_giay_to="010000001", loai_giay_to="Chứng minh nhân dân"),
            _vo_chong_item("Tran Thi B", so_giay_to="010000002", loai_giay_to="Chứng minh nhân dân"),
        ],
        ai_chu_cuoi=[],
    )

    result = VoChongResolver().resolve(_ctx([record]))

    assert result.confidence == 0.75
    entry = result.value[0]
    assert entry.DataVoChong.NguoiThuNhat.SoGiayTo == "010000001"
    assert entry.DataVoChong.NguoiThuNhat.LoaiGiayTo == "CMND"


def test_splits_joined_name_when_only_one_item_and_no_chu_cuoi() -> None:
    """OCR doi khi tra 2 nguoi trong 1 item, ten noi boi 'và'."""
    record = RawRecord(
        so_gcn="X",
        ai_chu_su_dung=[_vo_chong_item("Nguyen Van A và Tran Thi B")],
        ai_chu_cuoi=[],
    )

    result = VoChongResolver().resolve(_ctx([record]))

    assert result.confidence == 0.5
    entry = result.value[0]
    assert entry.DataVoChong.NguoiThuNhat.HoTen == "Nguyen Van A"
    assert entry.DataVoChong.NguoiThuHai.HoTen == "Tran Thi B"


def test_prefers_cccd_from_chu_su_dung_when_name_matches() -> None:
    """Quy tac 3: trung ho ten giua OCR va du lieu tu nhap -> uu tien so CCCD moi
    tu chu_su_dung (du lieu quet CCCD tai thoi diem thu thap)."""
    record = RawRecord(
        so_gcn="X",
        chu_su_dung=[
            ChuSuDungThucDia(ten="Nguyen Van A", so_giay_to="001199001234", dia_chi_thuong_tru="Ha Noi")
        ],
        ai_chu_su_dung=[
            _vo_chong_item("Nguyen Van A", so_giay_to="010000001", loai_giay_to="Chứng minh nhân dân"),
            _vo_chong_item("Tran Thi B", so_giay_to="010000002", loai_giay_to="Chứng minh nhân dân"),
        ],
        ai_chu_cuoi=[],
    )

    result = VoChongResolver().resolve(_ctx([record]))

    nguoi_a = result.value[0].DataVoChong.NguoiThuNhat
    nguoi_b = result.value[0].DataVoChong.NguoiThuHai
    assert nguoi_a.SoGiayTo == "001199001234"  # tu chu_su_dung, khong phai OCR
    assert nguoi_a.LoaiGiayTo == "CCCD"
    assert nguoi_b.SoGiayTo == "010000002"  # khong khop ten -> giu nguyen tu OCR
    assert nguoi_b.LoaiGiayTo == "CMND"


def test_missing_when_no_one_tagged_vo_chong() -> None:
    record = RawRecord(
        so_gcn="X",
        ai_chu_su_dung=[
            AiChuSuDungItem(ten_chu="Nguyen Van A", loai_doi_tuong="Cá nhân"),
        ],
    )

    result = VoChongResolver().resolve(_ctx([record]))

    assert result.value is None


def test_missing_when_more_than_two_people_tagged_and_no_valid_chu_cuoi() -> None:
    """4 nguoi cung gan 'Vo chong' (vd 2 the he trong cung 1 GCN) va chu_cuoi
    khong co dung 2 nguoi de doi chieu -> khong doan, tra ve missing."""
    record = RawRecord(
        so_gcn="X",
        ai_chu_su_dung=[
            _vo_chong_item("A"),
            _vo_chong_item("B"),
            _vo_chong_item("C"),
            _vo_chong_item("D"),
        ],
        ai_chu_cuoi=[],
    )

    result = VoChongResolver().resolve(_ctx([record]))

    assert result.value is None


def test_scans_across_multiple_attempts() -> None:
    """attempts[0] khong co ai_chu_su_dung, attempts[1] moi co - resolver phai
    quet ca 2 (dung tinh than ADR-002: khong duoc chi doc attempt dau/cuoi)."""
    attempt_1 = RawRecord(so_gcn="X", ai_chu_su_dung=[])
    attempt_2 = RawRecord(
        so_gcn="X",
        ai_chu_su_dung=[_vo_chong_item("Nguyen Van A"), _vo_chong_item("Tran Thi B")],
    )

    result = VoChongResolver().resolve(_ctx([attempt_1, attempt_2]))

    assert result.value is not None
    assert result.value[0].DataVoChong.NguoiThuNhat.HoTen == "Nguyen Van A"


# --------------------------------------------------------------------------- #
# CaNhanResolver (LoaiDoiTuong = 1)
# --------------------------------------------------------------------------- #


def test_ca_nhan_prefers_chu_cuoi_when_exactly_one_person() -> None:
    record = RawRecord(
        so_gcn="X",
        ai_chu_cuoi=[
            AiChuSuDungItem(ten_chu="Ngo A", so_giay_to="099000001", loai_giay_to="Căn cước công dân", dia_chi="Ha Noi"),
        ],
    )

    result = CaNhanResolver().resolve(_ctx([record]))

    assert result.confidence == 0.9
    entry = result.value[0]
    assert entry.LoaiDoiTuong == LOAI_DOI_TUONG_CA_NHAN
    assert entry.DataCaNhan.HoTen == "Ngo A"
    assert entry.DataCaNhan.SoGiayTo == "099000001"
    assert entry.DataCaNhan.LoaiGiayTo == "CCCD"
    assert entry.Id == entry.DataCaNhan.Id


def test_ca_nhan_falls_back_to_chu_su_dung_when_no_ocr_at_all() -> None:
    """Dung tinh huong thuc te trong 00004.xlsx (so_gcn='CG 748902'): khong co
    ai_chu_su_dung/ai_chu_cuoi nao ca, chi co chu_su_dung."""
    record = RawRecord(
        so_gcn="X",
        chu_su_dung=[
            ChuSuDungThucDia(ten="Ngo A", so_giay_to="090987900", dia_chi_thuong_tru="Ha noi")
        ],
    )

    result = CaNhanResolver().resolve(_ctx([record]))

    assert result.confidence == 0.6
    entry = result.value[0]
    assert entry.DataCaNhan.HoTen == "Ngo A"
    assert entry.DataCaNhan.SoGiayTo == "090987900"
    assert entry.DataCaNhan.LoaiGiayTo == "CCCD"
    assert entry.DataCaNhan.DiaChi == "Ha noi"


def test_ca_nhan_prefers_cccd_from_chu_su_dung_when_name_matches() -> None:
    """Quy tac 3 ap dung ca cho Ca nhan: OCR co CMND cu nhung trung ten voi
    chu_su_dung -> lay CCCD moi tu chu_su_dung."""
    record = RawRecord(
        so_gcn="X",
        chu_su_dung=[ChuSuDungThucDia(ten="Ngo A", so_giay_to="001199001234")],
        ai_chu_cuoi=[
            AiChuSuDungItem(ten_chu="Ngo A", so_giay_to="010000001", loai_giay_to="Chứng minh nhân dân")
        ],
    )

    result = CaNhanResolver().resolve(_ctx([record]))

    assert result.value[0].DataCaNhan.SoGiayTo == "001199001234"
    assert result.value[0].DataCaNhan.LoaiGiayTo == "CCCD"


def test_ca_nhan_missing_when_neither_source_has_exactly_one_person() -> None:
    record = RawRecord(so_gcn="X", ai_chu_cuoi=[], chu_su_dung=[])

    result = CaNhanResolver().resolve(_ctx([record]))

    assert result.value is None


def test_ca_nhan_missing_when_chu_cuoi_has_two_and_chu_su_dung_empty() -> None:
    """2 nguoi trong chu_cuoi khong tag 'Vo chong' -> ca VoChongResolver lan
    CaNhanResolver deu khong ap dung (dung, vi day co the la 2 dong thua ke khong
    phai vo chong - xem ADR-005)."""
    record = RawRecord(
        so_gcn="X",
        ai_chu_cuoi=[
            AiChuSuDungItem(ten_chu="A"),
            AiChuSuDungItem(ten_chu="B"),
        ],
    )

    result = CaNhanResolver().resolve(_ctx([record]))

    assert result.value is None


# --------------------------------------------------------------------------- #
# ChuSuDungSoHuusResolver (dispatcher)
# --------------------------------------------------------------------------- #


def test_dispatcher_picks_vo_chong_when_applicable() -> None:
    record = RawRecord(
        so_gcn="X",
        ai_chu_su_dung=[_vo_chong_item("Nguyen Van A"), _vo_chong_item("Tran Thi B")],
    )

    result = ChuSuDungSoHuusResolver().resolve(_ctx([record]))

    assert result.value[0].LoaiDoiTuong == LOAI_DOI_TUONG_VO_CHONG


def test_dispatcher_picks_ca_nhan_when_vo_chong_not_applicable() -> None:
    record = RawRecord(
        so_gcn="X",
        chu_su_dung=[ChuSuDungThucDia(ten="Ngo A", so_giay_to="090987900")],
    )

    result = ChuSuDungSoHuusResolver().resolve(_ctx([record]))

    assert result.value[0].LoaiDoiTuong == LOAI_DOI_TUONG_CA_NHAN


def test_dispatcher_missing_when_nothing_applies() -> None:
    record = RawRecord(so_gcn="X")

    result = ChuSuDungSoHuusResolver().resolve(_ctx([record]))

    assert result.value is None
