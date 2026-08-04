"""Resolver cho ChuSuDungSoHuus.

`ChuSuDungSoHuu` la kieu discriminated union (`LoaiDoiTuong` quyet dinh field
`Data*` nao duoc dien - xem models/payload.py). Moi LoaiDoiTuong duoc xu ly boi 1
class resolver rieng (`VoChongResolver`, `CaNhanResolver`...), nhung CHI 1 resolver
duy nhat (`ChuSuDungSoHuusResolver`) duoc dang ky vao registry cho field_path nay -
no dong vai tro dispatcher, thu tung loai theo thu tu uu tien va tra ve ket qua dau
tien khong missing. Ly do khong dang ky truc tiep tung class con: `ResolverRegistry`
khong cho 2 resolver cung field_path (xem registry.py) - va ve mat nghiep vu, "GCN
nay co bao nhieu chu so huu, loai gi" la 1 quyet dinh gan nhau, khong doc lap nhu
cac field cua DonDangKy.

Da xac nhan (2026-08-01, se bo sung them):

**LoaiDoiTuong = 3 ("Vợ chồng")**
1. Uu tien du lieu OCR, dac biet la OCR bien dong va chu cuoi (`ai_chu_cuoi`) hon
   la chu su dung ghi tren GCN goc (`ai_chu_su_dung`).
2. Thong tin giay to ca nhan uu tien CCCD (moi) hon CMND (cu).
3. Neu OCR va du lieu tu nhap (`chu_su_dung`) trung ho ten, uu tien lay so giay to
   theo CCCD moi - `chu_su_dung` la du lieu quet CCCD tai thoi diem thu thap nen
   duoc coi la nguon CCCD moi nhat.

**LoaiDoiTuong = 1 ("Cá nhân")** - cung quy tac 1 va 3 o tren, ap dung cho 1 nguoi
duy nhat thay vi 2.

CACH AP DUNG (Vo chong): `ai_chu_su_dung` (gan nhan "Loại đối tượng" tren tung
nguoi) duoc dung de XAC NHAN day la truong hop Vo chong (khong doan tu so luong
nguoi). Sau khi xac nhan, CHI TIET 2 nguoi uu tien lay tu `ai_chu_cuoi` neu co dung
2 nguoi (quy tac 1); neu khong, dung lai chinh 2 item da gan nhan "Vợ chồng" trong
`ai_chu_su_dung`.

CACH AP DUNG (Ca nhan): uu tien `ai_chu_cuoi` neu co DUNG 1 nguoi. Neu khong, fallback
ve `chu_su_dung` (thu thap tai cho) khi do CUNG chi co dung 1 nguoi - vi du thuc te
duy nhat quan sat duoc (so_gcn='CG 748902' trong 00004.xlsx) khong co OCR nao ca,
chi co `chu_su_dung`. **CO Y KHONG dung `ai_chu_su_dung` gan nhan "Cá nhân" lam
nguon fallob** nhu da lam voi "Vợ chồng": nhan "Cá nhân" trong `ai_chu_su_dung` co
the danh cho nhieu nguoi lich su khong con la chu hien tai (vd so_gcn='10101070103'
co 4 nguoi gan "Cá nhân" nhung chu cuoi that su chi co 1 nguoi) - dung so luong "Cá
nhân"-tagged lam tin hieu se khong dang tin cay nhu voi "Vợ chồng".

GIA DINH CHUA XAC NHAN (chung cho ca Vo chong va Ca nhan, can review khi co quy tac
tiep theo):
- DaChet luon la False - khong co nguon du lieu nao cho biet nguoi so huu da mat.
- "Ngày cấp định danh" trong du lieu OCR duoc coi la ngay cap giay to tuy than
  (NgayCapGiayToISO8601, chi co o NguoiSoHuu/Vo chong - DataCaNhan khong co field
  nay) - thuat ngu "dinh danh" co the am chi dinh danh dien tu, can xac nhan lai.
- Id (ChuSuDungSoHuu, DataVoChong/DataCaNhan, tung NguoiSoHuu) duoc sinh moi (uuid4)
  vi khong co nguon du lieu nao cung cap - mo phong dung cau truc trong payload mau.
- Khop ten giua OCR va `chu_su_dung` dung so sanh chuoi da chuan hoa (strip +
  casefold + gop khoang trang), KHONG fuzzy-match - mot so truong hop OCR sai
  chinh ta se khong khop duoc (vd "PHAN XUÂN DƯƠNG" OCR vs "Phan Xuân Dượng" thu
  thap, thay trong 00004.xlsx so_gcn=010105264600108), khi do resolver fallback ve
  du lieu giay to cua chinh item OCR thay vi bao loi.

PHAM VI CHUA XU LY (tra ve missing, khong doan):
- Vo chong: nhieu hon 2 nguoi cung duoc gan "Vo chong" ma `ai_chu_cuoi` cung khong
  co dung 2 nguoi de doi chieu.
- Ca nhan: `ai_chu_cuoi` khong co dung 1 nguoi VA `chu_su_dung` cung khong co dung
  1 nguoi.
- Cac LoaiDoiTuong khac ngoai Vo chong/Ca nhan (vd Thua ke) - chua co quy tac.
- 1 GCN co nhieu hon 1 "nhom" chu so huu cung luc (vd vua 1 ca nhan vua 1 cap vo
  chong dong so huu) - khong gap trong 00004.xlsx, dispatcher hien chi tra ve KET
  QUA DAU TIEN khop, chua gop nhieu nhom lai.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass

from land_normalizer.models.payload import (
    ChuSuDungSoHuu,
    DataCaNhanInfo,
    NguoiSoHuu,
    VoChongData,
)
from land_normalizer.models.raw_record import AiChuSuDungItem, ChuSuDungThucDia, RawRecord
from land_normalizer.resolvers.base import FieldResult, ResolverContext
from land_normalizer.resolvers.support import first_non_empty, parse_vn_date, to_int

LOAI_DOI_TUONG_CA_NHAN = 1
LOAI_DOI_TUONG_VO_CHONG = 3

_LOAI_GIAY_TO_MAP = {
    "chứng minh nhân dân": "CMND",
    "căn cước công dân": "CCCD",
}


def _normalize_loai_giay_to(raw: str | None) -> str | None:
    if not raw:
        return None
    return _LOAI_GIAY_TO_MAP.get(raw.strip().casefold(), raw.strip() or None)


def _normalize_name(raw: str | None) -> str:
    if not raw:
        return ""
    return " ".join(raw.strip().casefold().split())


def _split_vo_chong_names(ten_chu: str | None) -> list[str]:
    """OCR doi khi tra ve CA 2 nguoi trong 1 item duy nhat, ten noi boi ' va '
    (vd 'Nguyễn Anh Tuấn và Trần Thị Dường') thay vi 2 item rieng biet."""
    if not ten_chu:
        return []
    parts = re.split(r"\s+và\s+", ten_chu.strip(), flags=re.IGNORECASE)
    return [p.strip() for p in parts if p.strip()]


def _find_matching_chu_su_dung(
    attempts: list[RawRecord], ten_chu: str | None
) -> ChuSuDungThucDia | None:
    target = _normalize_name(ten_chu)
    if not target:
        return None
    for attempt in attempts:
        for entry in attempt.chu_su_dung:
            if _normalize_name(entry.ten) == target:
                return entry
    return None


def _resolve_so_giay_to(
    ten: str | None,
    own_so_giay_to: str | None,
    own_loai_giay_to_raw: str | None,
    attempts: list[RawRecord],
) -> tuple[str | None, str | None]:
    """Quy tac 3 (dung chung cho Vo chong va Ca nhan): trung ten voi chu_su_dung
    thi uu tien so CCCD tu do; khong thi dung giay to cua chinh nguon OCR."""
    matched = _find_matching_chu_su_dung(attempts, ten)
    if matched and matched.so_giay_to:
        return matched.so_giay_to, "CCCD"
    return own_so_giay_to, _normalize_loai_giay_to(own_loai_giay_to_raw)


# --------------------------------------------------------------------------- #
# LoaiDoiTuong = 3 - "Vo chong"
# --------------------------------------------------------------------------- #


@dataclass
class _PickedSource:
    items: list[AiChuSuDungItem]
    source: str
    confidence: float


def _pick_vo_chong_source_items(attempts: list[RawRecord]) -> _PickedSource | None:
    chu_su_dung, csd_idx = first_non_empty(attempts, lambda r: r.ai_chu_su_dung)
    if not chu_su_dung:
        return None

    vo_chong_items = [
        item for item in chu_su_dung if _normalize_name(item.loai_doi_tuong) == "vợ chồng"
    ]
    if not vo_chong_items:
        return None  # khong co dau hieu day la truong hop Vo chong

    # Da xac nhan la Vo chong (qua nhan "Loại đối tượng") -> uu tien lay CHI TIET
    # tu chu cuoi neu co dung 2 nguoi (quy tac 1: OCR bien dong/chu cuoi dang tin
    # hon GCN goc).
    chu_cuoi, cc_idx = first_non_empty(attempts, lambda r: r.ai_chu_cuoi)
    if chu_cuoi and len(chu_cuoi) == 2:
        return _PickedSource(
            items=chu_cuoi,
            source=(
                f"attempts[{cc_idx}].ai_chu_cuoi "
                f"(xac nhan 'Vo chong' qua attempts[{csd_idx}].ai_chu_su_dung)"
            ),
            confidence=0.9,
        )

    if len(vo_chong_items) == 2:
        return _PickedSource(
            items=vo_chong_items,
            source=f"attempts[{csd_idx}].ai_chu_su_dung (Loại đối tượng=Vợ chồng)",
            confidence=0.75,
        )

    if len(vo_chong_items) == 1:
        names = _split_vo_chong_names(vo_chong_items[0].ten_chu)
        if len(names) == 2:
            base = vo_chong_items[0].model_dump(by_alias=True)
            synthesized = [
                AiChuSuDungItem(**{**base, "Tên chủ": name}) for name in names
            ]
            return _PickedSource(
                items=synthesized,
                source=f"attempts[{csd_idx}].ai_chu_su_dung[0] (ten ghep boi 'và')",
                confidence=0.5,
            )

    return None  # so luong nguoi gan nhan Vo chong khong ro rang (vd 3, 4 nguoi)


def _build_nguoi(item: AiChuSuDungItem, attempts: list[RawRecord]) -> NguoiSoHuu:
    so_giay_to, loai_giay_to = _resolve_so_giay_to(
        item.ten_chu, item.so_giay_to, item.loai_giay_to, attempts
    )
    matched = _find_matching_chu_su_dung(attempts, item.ten_chu)
    dia_chi = item.dia_chi or (matched.dia_chi_thuong_tru if matched else None)

    return NguoiSoHuu(
        Id=str(uuid.uuid4()),
        HoTen=item.ten_chu,
        NamSinh=to_int(item.nam_sinh),
        GioiTinh=item.gioi_tinh or None,
        LoaiGiayTo=loai_giay_to,
        SoGiayTo=so_giay_to,
        NgayCapGiayToISO8601=parse_vn_date(item.ngay_cap_dinh_danh),
        NoiCapGiayTo=item.noi_cap or None,
        DiaChi=dia_chi,
        DaChet=False,
    )


@dataclass
class VoChongResolver:
    field_path: str = "ChuSuDungSoHuus"

    def resolve(self, ctx: ResolverContext) -> FieldResult:
        picked = _pick_vo_chong_source_items(ctx.attempts)
        if picked is None:
            return FieldResult.missing(
                note="Khong xac dinh duoc day la truong hop Vo chong voi dung 2 nguoi"
            )

        wrapper_id = str(uuid.uuid4())
        entry = ChuSuDungSoHuu(
            Id=wrapper_id,
            LoaiDoiTuong=LOAI_DOI_TUONG_VO_CHONG,
            DataVoChong=VoChongData(
                Id=wrapper_id,
                NguoiThuNhat=_build_nguoi(picked.items[0], ctx.attempts),
                NguoiThuHai=_build_nguoi(picked.items[1], ctx.attempts),
            ),
        )
        return FieldResult(value=[entry], confidence=picked.confidence, source=picked.source)


# --------------------------------------------------------------------------- #
# LoaiDoiTuong = 1 - "Ca nhan"
# --------------------------------------------------------------------------- #


@dataclass
class CaNhanResolver:
    field_path: str = "ChuSuDungSoHuus"

    def resolve(self, ctx: ResolverContext) -> FieldResult:
        chu_cuoi, cc_idx = first_non_empty(ctx.attempts, lambda r: r.ai_chu_cuoi)
        if chu_cuoi and len(chu_cuoi) == 1:
            ten, own_so_giay_to, own_loai_giay_to, dia_chi = (
                chu_cuoi[0].ten_chu,
                chu_cuoi[0].so_giay_to,
                chu_cuoi[0].loai_giay_to,
                chu_cuoi[0].dia_chi,
            )
            source = f"attempts[{cc_idx}].ai_chu_cuoi"
            confidence = 0.9
        else:
            chu_su_dung, csd_idx = first_non_empty(ctx.attempts, lambda r: r.chu_su_dung)
            if not chu_su_dung or len(chu_su_dung) != 1:
                return FieldResult.missing(
                    note="Khong co dung 1 nguoi trong ai_chu_cuoi hoac chu_su_dung"
                )
            ten, own_so_giay_to, own_loai_giay_to, dia_chi = (
                chu_su_dung[0].ten,
                chu_su_dung[0].so_giay_to,
                "Căn cước công dân",  # chu_su_dung la du lieu quet CCCD tai cho
                chu_su_dung[0].dia_chi_thuong_tru,
            )
            source = f"attempts[{csd_idx}].chu_su_dung (khong co OCR de uu tien)"
            confidence = 0.6

        so_giay_to, loai_giay_to = _resolve_so_giay_to(
            ten, own_so_giay_to, own_loai_giay_to, ctx.attempts
        )
        wrapper_id = str(uuid.uuid4())
        entry = ChuSuDungSoHuu(
            Id=wrapper_id,
            LoaiDoiTuong=LOAI_DOI_TUONG_CA_NHAN,
            DataCaNhan=DataCaNhanInfo(
                Id=wrapper_id,
                HoTen=ten,
                LoaiGiayTo=loai_giay_to,
                SoGiayTo=so_giay_to,
                DiaChi=dia_chi,
                DaChet=False,
            ),
        )
        return FieldResult(value=[entry], confidence=confidence, source=source)


# --------------------------------------------------------------------------- #
# Dispatcher - resolver duy nhat duoc dang ky vao registry
# --------------------------------------------------------------------------- #


@dataclass
class ChuSuDungSoHuusResolver:
    field_path: str = "ChuSuDungSoHuus"

    def resolve(self, ctx: ResolverContext) -> FieldResult:
        for resolver in (VoChongResolver(), CaNhanResolver()):
            result = resolver.resolve(ctx)
            if result.value is not None:
                return result
        return FieldResult.missing(
            note="Khong khop loai doi tuong nao da co quy tac (Vo chong, Ca nhan)"
        )


RESOLVERS = [ChuSuDungSoHuusResolver()]
