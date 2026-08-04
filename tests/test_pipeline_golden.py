"""Golden test: chay full pipeline tren 00004.xlsx, so voi payload.json mau.

CHU Y: hien tai chi 2 field co resolver (DonDangKy.XaId, DonDangKy.NgayDangKyISO8601)
nen test nay CHI kiem tra 2 field do, khong so sanh toan bo payload. Khi them resolver
moi cho field nao, them assertion tuong ung cho field do vao day - test nay se lon dan
theo dung toc do ban cung cap quy tac nghiep vu.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from land_normalizer.grouping.attempt_selector import group_by_so_gcn
from land_normalizer.ingestion.excel_source import ExcelSourceAdapter
from land_normalizer.pipeline import run_from_records
from land_normalizer.registry import build_default_registry

TARGET_SO_GCN = "10101070103"


def test_duplicate_gcn_attempts_are_not_dropped_before_resolving(
    sample_xlsx_path: Path,
) -> None:
    """so_gcn '10101070103' xuat hien 2 lan trong 00004.xlsx (dong 4 va 5, noi dung
    OCR lech nhau - vd chi dong 4 co ai_gcn_so_vao_so). Pipeline phai giu ca 2 de
    resolver tu quyet dinh, khong duoc am tham loai bo 1 dong ngay tu buoc gom."""
    records = list(ExcelSourceAdapter(sample_xlsx_path).iter_records())

    groups = group_by_so_gcn(records)

    assert len(groups[TARGET_SO_GCN]) == 2
    assert groups[TARGET_SO_GCN][0].ai_gcn_so_vao_so == "13079 2000"
    # "khong co gia tri" co the la None hoac "" tuy cach o luu tren file nguon -
    # ca 2 deu la "rong" theo dung nghia cua resolvers/support.py::first_non_empty,
    # nen chi can kiem tra falsy, khong ep cung 1 dang bieu dien.
    assert not groups[TARGET_SO_GCN][1].ai_gcn_so_vao_so


def test_don_dang_ky_fields_match_expected_payload(
    sample_xlsx_path: Path, expected_payload_path: Path
) -> None:
    expected = json.loads(expected_payload_path.read_text(encoding="utf-8"))

    records = ExcelSourceAdapter(sample_xlsx_path).iter_records()
    registry = build_default_registry()
    fixed_now = datetime(2026, 7, 31, tzinfo=timezone.utc)

    results = {
        r.so_gcn: r
        for r in run_from_records(records, registry=registry, processed_at=fixed_now)
    }

    assert TARGET_SO_GCN in results
    build_result = results[TARGET_SO_GCN]

    assert build_result.payload.DonDangKy.XaId == expected["DonDangKy"]["XaId"]
    assert (
        build_result.payload.DonDangKy.NgayDangKyISO8601
        == expected["DonDangKy"]["NgayDangKyISO8601"]
    )

    # Cac field khac cua DonDangKy va toan bo ThuaDats/Nhas/GiayChungNhans chua co
    # resolver -> con "missing", day la trang thai mong doi o giai doan nay.
    assert "DonDangKy.XaId" not in build_result.missing_fields
    assert "DonDangKy.NgayDangKyISO8601" not in build_result.missing_fields

    # KHONG assert build_result.payload.ChuSuDungSoHuus == expected["ChuSuDungSoHuus"]:
    # expected_payload.json mau co ChuSuDungSoHuus=[] cho GCN nay, nhung day la
    # payload duoc soan truoc khi co quy tac cho ChuSuDungSoHuus (chi la placeholder
    # rong, khong phai khang dinh nghiep vu "GCN nay khong co chu so huu"). Sau khi
    # them CaNhanResolver, GCN nay (chu cuoi tu ai_chu_cuoi = "Nguyễn Duy Bình", 1
    # nguoi) duoc resolve ra 1 ChuSuDungSoHuu - xem lich-su-phat-trien.md muc
    # "ChuSuDungSoHuus, LoaiDoiTuong=1" de biet ly do khong coi day la loi.

    # ThuaDats: khac voi ChuSuDungSoHuus, phan nay trong expected_payload.json LA
    # ground-truth that (khong phai placeholder) - so sanh day du, tru Id cua
    # DaMucDich (sinh ngau nhien, khong sourced tu du lieu).
    assert len(build_result.payload.ThuaDats) == 1
    thua_dat = build_result.payload.ThuaDats[0]
    expected_thua_dat = expected["ThuaDats"][0]
    assert thua_dat.Id == expected_thua_dat["Id"]
    assert thua_dat.XaId == expected_thua_dat["XaId"]
    assert thua_dat.SoHieuToBanDo == expected_thua_dat["SoHieuToBanDo"]
    assert thua_dat.SoThuTuThua == expected_thua_dat["SoThuTuThua"]
    assert thua_dat.DienTich == expected_thua_dat["DienTich"]
    assert thua_dat.DienTichPhapLy == expected_thua_dat["DienTichPhapLy"]
    assert thua_dat.DiaChi == expected_thua_dat["DiaChi"]

    assert len(thua_dat.DaMucDichs) == 1
    da_muc_dich = thua_dat.DaMucDichs[0]
    expected_da_muc_dich = expected_thua_dat["DaMucDichs"][0]
    for field in (
        "SoHieuToBanDo",
        "SoThuTuThua",
        "LoaiMucDichSuDungDatId",
        "KyHieuMucDich",
        "DienTich",
        "ThoiHanSuDungLauDai",
        "ThoiHanSuDung",
        "NgayHetHanSuDungISO8601",
        "DatTranhChap",
        "SuDungChung",
        "GhiChu",
        "NguonGocChiTiet",
    ):
        assert getattr(da_muc_dich, field) == expected_da_muc_dich[field], field

    # Nhas: cung la ground-truth that (khong phai placeholder) - so sanh day du
    # tru Id (sinh ngau nhien).
    assert len(build_result.payload.Nhas) == 1
    nha = build_result.payload.Nhas[0]
    expected_nha = expected["Nhas"][0]
    for field in (
        "SoNha",
        "SoTang",
        "LoaiTaiSanNhaId",
        "LoaiCapNhaId",
        "DienTichSan",
        "DienTichXayDung",
        "DienTichSuDung",
        "DienTichSoHuuChung",
        "DienTichSoHuuRieng",
        "NamXayDung",
        "NamHoanThanh",
    ):
        assert getattr(nha, field) == expected_nha[field], field

    # GiayChungNhans: SoHieuGiayChungNhan va NgayVaoSoISO8601 khop dung ground-truth.
    assert len(build_result.payload.GiayChungNhans) == 1
    gcn_info = build_result.payload.GiayChungNhans[0].GiayChungNhan
    expected_gcn_info = expected["GiayChungNhans"][0]["GiayChungNhan"]
    assert gcn_info.SoHieuGiayChungNhan == expected_gcn_info["SoHieuGiayChungNhan"]
    assert gcn_info.NgayVaoSoISO8601 == expected_gcn_info["NgayVaoSoISO8601"]

    # KHONG khop voi ground-truth (2 mau thuan da phat hien, xem docstring dau
    # resolvers/giay_chung_nhan.py va lich-su-phat-trien.md - can nguoi dung xac
    # nhan lai):
    # 1. SoVaoSo: nguon (attempts[0].ai_gcn_so_vao_so = "13079 2000") khac null.
    assert gcn_info.SoVaoSo == "13079 2000"
    assert expected_gcn_info["SoVaoSo"] is None
    # 2. Phan loai theo dung quy tac moi (11 chu so + cap truoc 06/09/2006) ra
    #    Nghi dinh 60, khac voi ground-truth ghi Nghi dinh 90.
    assert gcn_info.TenLoaiGiayChungNhan == "Giấy chứng nhận QSHNƠ & QSDĐƠ theo Nghị định 60/NĐ-CP"
    assert expected_gcn_info["TenLoaiGiayChungNhan"] == "Giấy chứng nhận QSHNƠ & QSDĐƠ theo Nghị định 90/NĐ-CP"


def test_vo_chong_resolver_on_real_gcn_with_married_couple(
    sample_xlsx_path: Path,
) -> None:
    """so_gcn '10101132682' trong 00004.xlsx co dung 2 chu su dung gan nhan
    'Vợ chồng' (Phạm Thị Mùi, Đặng Văn Kim) - dung lam vi du that cho resolver,
    khac voi cac test tong hop trong test_resolvers/test_chu_su_dung.py."""
    records = ExcelSourceAdapter(sample_xlsx_path).iter_records()
    results = {r.so_gcn: r for r in run_from_records(records)}

    entry = results["10101132682"].payload.ChuSuDungSoHuus[0]

    ten_list = {entry.DataVoChong.NguoiThuNhat.HoTen, entry.DataVoChong.NguoiThuHai.HoTen}
    assert ten_list == {"Phạm Thị Mùi", "Đặng Văn Kim"}

    # "Phạm Thị Mùi" co trong chu_su_dung (thu thap tai cho) -> lay SoGiayTo tu do
    # (CCCD moi), theo dung quy tac 3.
    nguoi_mui = next(
        p
        for p in (entry.DataVoChong.NguoiThuNhat, entry.DataVoChong.NguoiThuHai)
        if p.HoTen == "Phạm Thị Mùi"
    )
    assert nguoi_mui.SoGiayTo == "001154030662"
    assert nguoi_mui.LoaiGiayTo == "CCCD"


def test_ca_nhan_resolver_on_real_gcn_without_any_ocr(sample_xlsx_path: Path) -> None:
    """so_gcn 'CG 748902' khong co OCR nao ca (ai_ocr_status rieng, khong co
    ai_chu_su_dung/ai_chu_cuoi) - chi co chu_su_dung voi dung 1 nguoi ('Ngô A').
    Day chinh la vi du goc nguoi dung cung cap cho truong hop LoaiDoiTuong=1."""
    records = ExcelSourceAdapter(sample_xlsx_path).iter_records()
    results = {r.so_gcn: r for r in run_from_records(records)}

    entry = results["CG 748902"].payload.ChuSuDungSoHuus[0]

    assert entry.LoaiDoiTuong == 1
    assert entry.DataCaNhan.HoTen == "Ngô A"
    assert entry.DataCaNhan.LoaiGiayTo == "CCCD"
    assert entry.DataCaNhan.SoGiayTo == "090987900"
    assert entry.DataCaNhan.DiaChi == "Hà nội"
    assert entry.DataCaNhan.DaChet is False
