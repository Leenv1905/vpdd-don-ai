"""Resolver cho GiayChungNhans.

CHI resolve `GiayChungNhanInfo` (mo ta ban than giay chung nhan: so hieu, ngay vao
so, loai giay...) tu OCR. CHUA resolve `PhapNhanId`/`ThuaDatIds`/`DaMucDichIds`/
`NhaIds` - xem "GIOI HAN KIEN TRUC" o cuoi file.

=== NGUON `SoHieuGiayChungNhan` (sua 2026-08-03, xem lich-su-phat-trien.md) ===

BAN DAU dung `ai_gcn_so_phat_hanh` (OCR "Số phát hành") lam nguon duy nhat. Phat
hien qua thuc te (GCN `010117624804106` trong file test cua nguoi dung - khong
phai `00004.xlsx`): field OCR nay THUONG XUYEN rong hoac sai (~14% rong hoan
toan tren 1 file 2231 dong; trong so con lai, ~37% KHAC voi `so_gcn` - vd OCR
thieu/thua tien to chu, doc nham chu so, hoac doc nham sang van ban khac hoan
toan - xem vi du trong lich-su-phat-trien.md). `so_gcn` (cot dau tien, khong
phai OCR - nguon goc chua ro nhung on dinh hon han) on dinh hon nhieu.

Nguoi dung xac nhan (2026-08-03): **doi han sang uu tien `so_gcn`**, chi fallback
ve `ai_gcn_so_phat_hanh` (OCR) khi `so_gcn` rong (thuc te gan nhu khong xay ra vi
`RawRecord.so_gcn` la field bat buoc, va `ExcelSourceAdapter` da loc bo dong khong
co `so_gcn` tu buoc doc file). Khi ca 2 cung co nhung KHAC nhau, van dung `so_gcn`
va ghi lai gia tri OCR khac biet vao `FieldResult.note` de con nguoi review khi
can (khong am tham bo qua chenh lech).

=== Phan loai "Loai GCN" (quy tac cung cap 2026-08-01) ===

Dua vao dinh dang `SoHieuGiayChungNhan` (gio la `so_gcn`, xem tren) va ngay cap
(tu OCR "Ngày cấp", `ai_gcn_ngay_cap`):

1. Luat Dat Dai 1993: 1 chu cai + 6 so (vd "B123456").
2. Luat Dat Dai 2003: bat dau bang 'A', 2 chu cai (AB, AC, AD...) + 6 so.
3. NĐ 88/NĐ-CP: 2 chu cai KHAC 2003 (bat dau tu B, C, D... khong phai A) + 6 so,
   cap TRUOC 01/07/2014.
4. NĐ 43/NĐ-CP: cung dinh dang 2 chu cai (B, C, D...) + 6 so nhu tren, nhung cap
   SAU 01/07/2014.
5. NĐ 60/NĐ-CP: so hieu la 1 dai 11 chu so, ngay cap TRUOC 06/09/2006.
6. NĐ 90/NĐ-CP: so hieu la 1 dai 15 chu so, ngay cap SAU 06/09/2006.

Du lieu thuc te co khoang trang giua phan chu va phan so (vd "AE 993401",
"CG 748902") - `_classify_loai_gcn` bo qua khoang trang truoc khi doi chieu mau.

=== MAU THUAN DA PHAT HIEN - CAN NGUOI DUNG XAC NHAN ===

`payload.json` mau ban dau (GCN `10101070103`) co `SoHieuGiayChungNhan =
"10101070103"` (11 chu so) va `NgayVaoSoISO8601 = "2000-08-15"` (TRUOC
06/09/2006) - theo dung quy tac tren, day PHAI la NĐ 60/NĐ-CP. Nhung
`payload.json` mau lai ghi `TenLoaiGiayChungNhan = "Giấy chứng nhận QSHNƠ &
QSDĐƠ theo Nghị định 90/NĐ-CP"` (NĐ 90) va `LoaiGiayChungNhanId = 4`,
`MaLoaiGiayChungNhan = "GCN QSD NHÀ Ở VÀ QSD ĐẤT Ở 90"`.

Resolver nay UU TIEN tuan theo quy tac vua duoc cung cap (ro rang, co chu dich)
hon vi du cu (co the la ban nhap truoc khi co quy tac chinh thuc - da tung gap
tinh huong tuong tu voi ChuSuDungSoHuus, xem lich-su-phat-trien.md). Ket qua:
GCN nay se duoc resolver phan loai la NĐ 60, khac vi du mau. CAN NGUOI DUNG XAC
NHAN LAI xem quy tac hay vi du mau moi la dung. (Doi nguon sang so_gcn ngay
2026-08-03 KHONG anh huong ket luan nay - o dong nay so_gcn == ai_gcn_so_phat_hanh
== "10101070103".)

=== Bang tra cuu LoaiGiayChungNhanId / MaLoaiGiayChungNhan ===

CHI CO 1 muc duoc xac nhan qua vi du that: NĐ 90 -> `LoaiGiayChungNhanId=4`,
`MaLoaiGiayChungNhan="GCN QSD NHÀ Ở VÀ QSD ĐẤT Ở 90"`. 5 loai con lai (Luat 1993,
Luat 2003, NĐ 88, NĐ 43, NĐ 60) CHUA co ID/ma so tuong ung - CHI dien
`TenLoaiGiayChungNhan` (lay theo dung van ban mo ta cua nguoi dung, cung phong
cach voi ten day du cua NĐ 90), con `LoaiGiayChungNhanId`/`MaLoaiGiayChungNhan`
de `None` de khong doan ma nghiep vu.

=== GIOI HAN KIEN TRUC: chua resolve PhapNhanId/ThuaDatIds/DaMucDichIds/NhaIds ===

Cac field nay can THAM CHIEU sang cac object da resolve o CHO KHAC trong CUNG 1
payload (vd ThuaDatIds can biet ThuaDats da duoc resolve ra Id gi) - nhung
`ResolverContext` hien chi mang `attempts` (du lieu nguon), KHONG mang payload
dang duoc dung dang (xem resolvers/base.py). Day la gioi han kien truc thuc su,
khong phai thieu sot: can thiet ke them (vd ResolverContext mang them payload
dang xay, hoac 1 buoc "lien ket" chay SAU khi moi whole-list resolver da chay
xong) truoc khi lam duoc phan nay - chua lam vi chua co yeu cau/quy tac cho no.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import date

from land_normalizer.models.payload import GiayChungNhan, GiayChungNhanInfo
from land_normalizer.resolvers.base import FieldResult, ResolverContext
from land_normalizer.resolvers.support import first_non_empty, parse_vn_date, parse_vn_date_obj

_RE_TWO_LETTER = re.compile(r"^([A-Z])[A-Z]\d{6}$")
_RE_ONE_LETTER = re.compile(r"^[A-Z]\d{6}$")
_RE_ALL_DIGITS = re.compile(r"^\d+$")

_ND_88_43_CUTOFF = date(2014, 7, 1)
_ND_60_90_CUTOFF = date(2006, 9, 6)

_LOAI_GCN_INFO: dict[str, dict[str, object]] = {
    "luat_1993": {
        "LoaiGiayChungNhanId": None,
        "MaLoaiGiayChungNhan": None,
        "TenLoaiGiayChungNhan": "Giấy chứng nhận QSDĐ theo Luật Đất Đai 1993",
    },
    "luat_2003": {
        "LoaiGiayChungNhanId": None,
        "MaLoaiGiayChungNhan": None,
        "TenLoaiGiayChungNhan": "Giấy chứng nhận QSDĐ theo Luật Đất Đai 2003",
    },
    "nd_88": {
        "LoaiGiayChungNhanId": None,
        "MaLoaiGiayChungNhan": None,
        "TenLoaiGiayChungNhan": "Giấy chứng nhận QSDĐƠ & QSHNƠ và TSKGLVĐ theo Nghị định 88/NĐ-CP",
    },
    "nd_43": {
        "LoaiGiayChungNhanId": None,
        "MaLoaiGiayChungNhan": None,
        "TenLoaiGiayChungNhan": "Giấy chứng nhận QSDĐƠ & QSHNƠ và TSKGLVĐ theo Nghị định 43/NĐ-CP",
    },
    "nd_60": {
        "LoaiGiayChungNhanId": None,
        "MaLoaiGiayChungNhan": None,
        "TenLoaiGiayChungNhan": "Giấy chứng nhận QSHNƠ & QSDĐƠ theo Nghị định 60/NĐ-CP",
    },
    "nd_90": {
        "LoaiGiayChungNhanId": 4,
        "MaLoaiGiayChungNhan": "GCN QSD NHÀ Ở VÀ QSD ĐẤT Ở 90",
        "TenLoaiGiayChungNhan": "Giấy chứng nhận QSHNƠ & QSDĐƠ theo Nghị định 90/NĐ-CP",
    },
}


def _classify_loai_gcn(so_hieu: str, ngay_cap: date | None) -> tuple[str | None, str | None]:
    """Tra ve (khoa noi bo de tra _LOAI_GCN_INFO, ghi chu). Khoa noi bo KHONG phai
    gia tri xuat ra payload."""
    compact = re.sub(r"\s+", "", so_hieu or "").upper()
    if not compact:
        return None, "SoHieuGiayChungNhan rong"

    two_letter = _RE_TWO_LETTER.match(compact)
    if two_letter:
        if two_letter.group(1) == "A":
            return "luat_2003", None
        if ngay_cap is None:
            return None, "2 chu cai (khac 2003) + 6 so nhung thieu ngay cap de phan biet ND88/ND43"
        return ("nd_43" if ngay_cap >= _ND_88_43_CUTOFF else "nd_88"), None

    if _RE_ONE_LETTER.match(compact):
        return "luat_1993", None

    if _RE_ALL_DIGITS.match(compact):
        if ngay_cap is None:
            return None, f"So hieu toan chu so ({len(compact)} so) nhung thieu ngay cap de phan loai ND60/ND90"
        if len(compact) == 11:
            if ngay_cap < _ND_60_90_CUTOFF:
                return "nd_60", None
            return None, "So hieu 11 chu so nhung ngay cap sau 06/09/2006 - khong khop mau nao (ND60 can truoc moc nay)"
        if len(compact) == 15:
            if ngay_cap >= _ND_60_90_CUTOFF:
                return "nd_90", None
            return None, "So hieu 15 chu so nhung ngay cap truoc 06/09/2006 - khong khop mau nao (ND90 can sau moc nay)"
        return None, f"So hieu toan chu so nhung co {len(compact)} chu so (khong phai 11 hay 15)"

    return None, f"Dinh dang SoHieuGiayChungNhan khong khop mau nao da biet: {compact!r}"


@dataclass
class GiayChungNhansResolver:
    field_path: str = "GiayChungNhans"

    def resolve(self, ctx: ResolverContext) -> FieldResult:
        ocr_so_phat_hanh, ocr_idx = first_non_empty(ctx.attempts, lambda r: r.ai_gcn_so_phat_hanh)

        so_hieu = ctx.so_gcn
        source = "so_gcn"
        if not so_hieu:
            # Thuc te gan nhu khong xay ra (xem docstring dau file) - giu de
            # phong thu, khong gia dinh so_gcn luon co.
            if not ocr_so_phat_hanh:
                return FieldResult.missing(
                    note="Khong co so_gcn lan ai_gcn_so_phat_hanh (OCR) o bat ky attempt nao"
                )
            so_hieu = ocr_so_phat_hanh
            source = f"attempts[{ocr_idx}].ai_gcn_so_phat_hanh (fallback, so_gcn rong)"

        mismatch_note = None
        if ocr_so_phat_hanh and ocr_so_phat_hanh.strip() != so_hieu.strip():
            mismatch_note = f"Khac voi OCR ai_gcn_so_phat_hanh={ocr_so_phat_hanh!r}"

        so_vao_so, _ = first_non_empty(ctx.attempts, lambda r: r.ai_gcn_so_vao_so)
        ngay_cap_raw, _ = first_non_empty(ctx.attempts, lambda r: r.ai_gcn_ngay_cap)
        ngay_cap_date = parse_vn_date_obj(ngay_cap_raw)

        loai_key, classify_note = _classify_loai_gcn(so_hieu, ngay_cap_date)
        loai_info = _LOAI_GCN_INFO.get(loai_key, {}) if loai_key else {}

        info = GiayChungNhanInfo(
            Id=str(uuid.uuid4()),
            LoaiGiayChungNhanId=loai_info.get("LoaiGiayChungNhanId"),
            MaLoaiGiayChungNhan=loai_info.get("MaLoaiGiayChungNhan"),
            TenLoaiGiayChungNhan=loai_info.get("TenLoaiGiayChungNhan"),
            SoHieuGiayChungNhan=so_hieu,
            SoHoSoGoc=None,
            SoVaoSo=so_vao_so,
            SoVaoSoCu=None,
            NgayVaoSoISO8601=parse_vn_date(ngay_cap_raw),
            TinhTrangGiayChungNhan=None,
            DaCongNhanPhapLy=None,
        )
        entry = GiayChungNhan(
            GiayChungNhan=info,
            PhapNhanId=None,
            ThuaDatIds=[],
            DaMucDichIds=[],
            NhaIds=[],
        )

        note = " ; ".join(n for n in (classify_note, mismatch_note) if n) or None
        confidence = 0.85 if loai_key else 0.5
        return FieldResult(value=[entry], confidence=confidence, source=source, note=note)


RESOLVERS = [GiayChungNhansResolver()]
