"""Output contract - khop 1:1 voi payload.json mau (tests/fixtures/00004/expected_payload.json).

Dat ten field trung PascalCase voi payload.json de `model_dump(mode="json")` xuat ra
dung JSON dich ma khong can alias. Day la "hop dong" on dinh: neu backend doi schema,
chi sua file nay + cac resolver lien quan.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class _PayloadModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class DonDangKyInfo(_PayloadModel):
    XaId: str | None = None
    MaDonDangKy: str | None = None
    NgayDangKyISO8601: str | None = None
    GhiChu: str | None = None


class NguoiSoHuu(_PayloadModel):
    Id: str | None = None
    HoTen: str | None = None
    NamSinh: int | None = None
    GioiTinh: str | None = None
    LoaiGiayTo: str | None = None
    SoGiayTo: str | None = None
    NgayCapGiayToISO8601: str | None = None
    NoiCapGiayTo: str | None = None
    DiaChi: str | None = None
    DaChet: bool | None = None


class VoChongData(_PayloadModel):
    Id: str | None = None
    NguoiThuNhat: NguoiSoHuu = NguoiSoHuu()
    NguoiThuHai: NguoiSoHuu = NguoiSoHuu()


class DataCaNhanInfo(_PayloadModel):
    """Luu y: shape NHO HON NguoiSoHuu (khong co NamSinh, GioiTinh,
    NgayCapGiayToISO8601, NoiCapGiayTo) - la 1 DTO rieng cua backend, khong phai
    ban rut gon cua NguoiSoHuu."""

    Id: str | None = None
    HoTen: str | None = None
    LoaiGiayTo: str | None = None
    SoGiayTo: str | None = None
    DiaChi: str | None = None
    DaChet: bool | None = None


class ChuSuDungSoHuu(_PayloadModel):
    """LoaiDoiTuong quyet dinh field Data* nao duoc dien (kieu discriminated union).
    Da XAC NHAN: LoaiDoiTuong=1 la "Ca nhan" -> dien DataCaNhan; LoaiDoiTuong=3 la
    "Vo chong" -> dien DataVoChong. Cac ma LoaiDoiTuong khac (vd Thua ke...) va
    Data* tuong ung CHUA duoc cung cap - se bo sung khi co quy tac (xem
    resolvers/chu_su_dung.py)."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    Id: str | None = None
    LoaiDoiTuong: int | None = None
    DataVoChong: VoChongData | None = None
    DataCaNhan: DataCaNhanInfo | None = None


class DaMucDich(_PayloadModel):
    Id: str | None = None
    SoHieuToBanDo: int | float | None = None
    SoThuTuThua: int | float | None = None
    LoaiMucDichSuDungDatId: int | str | None = None
    KyHieuMucDich: str | None = None
    DienTich: float | None = None
    ThoiHanSuDungLauDai: bool | None = None
    ThoiHanSuDung: str | None = None
    NgayHetHanSuDungISO8601: str | None = None
    DatTranhChap: bool | None = None
    SuDungChung: bool | None = None
    GhiChu: str | None = None
    NguonGocChiTiet: str | None = None


class ThuaDat(_PayloadModel):
    Id: str | None = None
    XaId: str | None = None
    SoHieuToBanDo: int | float | None = None
    SoThuTuThua: int | float | None = None
    DienTich: float | None = None
    DienTichPhapLy: float | None = None
    DiaChi: str | None = None
    DaMucDichs: list[DaMucDich] = []


class Nha(_PayloadModel):
    Id: str | None = None
    SoNha: str | None = None
    SoTang: str | None = None
    LoaiTaiSanNhaId: int | str | None = None
    LoaiCapNhaId: int | str | None = None
    DienTichSan: float | None = None
    DienTichXayDung: float | None = None
    DienTichSuDung: float | None = None
    DienTichSoHuuChung: float | None = None
    DienTichSoHuuRieng: float | None = None
    NamXayDung: int | None = None
    NamHoanThanh: int | None = None


class GiayChungNhanInfo(_PayloadModel):
    Id: str | None = None
    LoaiGiayChungNhanId: int | str | None = None
    MaLoaiGiayChungNhan: str | None = None
    TenLoaiGiayChungNhan: str | None = None
    SoHieuGiayChungNhan: str | None = None
    SoHoSoGoc: str | None = None
    SoVaoSo: str | None = None
    SoVaoSoCu: str | None = None
    NgayVaoSoISO8601: str | None = None
    TinhTrangGiayChungNhan: int | None = None
    DaCongNhanPhapLy: int | None = None


class GiayChungNhan(_PayloadModel):
    GiayChungNhan: GiayChungNhanInfo = GiayChungNhanInfo()
    PhapNhanId: str | None = None
    ThuaDatIds: list[str] = []
    DaMucDichIds: list[str] = []
    NhaIds: list[str] = []


class HoSoQuet(_PayloadModel):
    BucketName: str | None = None
    FilePath: str | None = None
    SoGcn: str | None = None


class Payload(_PayloadModel):
    DonDangKy: DonDangKyInfo = DonDangKyInfo()
    ChuSuDungSoHuus: list[ChuSuDungSoHuu] = []
    ThuaDats: list[ThuaDat] = []
    Nhas: list[Nha] = []
    GiayChungNhans: list[GiayChungNhan] = []
    HoSoQuets: list[HoSoQuet] = []
