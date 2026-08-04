# Module `models`

Vị trí: `src/land_normalizer/models/`

## Mục đích

Định nghĩa 2 hợp đồng dữ liệu (contract) ổn định nhất dự án - mọi module khác đều phụ thuộc vào đây:

- `raw_record.py` - **input contract**: hình dạng 1 bản ghi dữ liệu thu thập+OCR, bất kể đến từ Excel hay API.
- `payload.py` - **output contract**: hình dạng payload đích, khớp 1:1 `payload.json` mẫu.

## `raw_record.py`

### `RawRecord`

Trường | Ý nghĩa | Nguồn gốc trong Excel mẫu
---|---|---
`so_gcn` | Số hiệu GCN, khóa dùng để gom các attempt | cột `so_gcn`
`ai_ocr_status`, `error_message` | Trạng thái/lỗi lần xử lý trước (nếu có) | `ai_ocr_status`, `error_message`
`nguoi_gui` (`NguoiGui`) | Người thu thập | `nguoi_gui`
`chu_su_dung` (`list[ChuSuDungThucDia]`) | Chủ sử dụng nhập tay tại hiện trường | `chu_su_dung`
`parcels_json` (`list[ParcelThucDia]`) | Thửa đất xác định tại hiện trường (có GPS) | `parcels_json`
`dia_chi_chi_tiet`, `loai_yeu_cau` | Địa chỉ, loại yêu cầu | cột cùng tên
`ai_gcn_so_phat_hanh`, `ai_gcn_ma_vach`, `ai_gcn_so_vao_so`, `ai_gcn_ngay_cap` | Thông tin GCN đọc từ OCR | cột `ai_gcn_*`
`ai_chu_su_dung`, `ai_chu_cuoi` (`list[AiChuSuDungItem]`) | Chủ sở hữu ghi trên GCN / chủ hiện tại sau biến động, đọc từ OCR | `ai_chu_su_dung`, `ai_chu_cuoi`
`ai_thua_dat` (`list[AiThuaDatItem]`) | Thửa đất đọc từ OCR, có `muc_dich_su_dung` lồng bên trong | `ai_thua_dat`
`ai_tai_san` (`list[AiTaiSanItem]`) | Tài sản gắn liền với đất (nhà...) đọc từ OCR | `ai_tai_san`
`ai_bien_dong` (`list[AiBienDongItem]`) | Lịch sử biến động, văn bản tự do | `ai_bien_dong`
`gcn_paths`, `pdf_path` | Đường dẫn ảnh/PDF đã quét | cột cùng tên
`trang_thai`, `ghi_chu_xu_ly`, `merge_message` | Trạng thái xử lý ở hệ thống nguồn | cột cùng tên
`source_row_ref` | Vết tích nguồn (vd `"00004.xlsx#row4"`), chỉ phục vụ debug, không thuộc payload đích | do `ExcelSourceAdapter` gán

**Quyết định thiết kế quan trọng**: các sub-model OCR (`AiChuSuDungItem`, `AiThuaDatItem`, `AiMucDichSuDungItem`, `AiTaiSanItem`, `AiBienDongItem`) dùng `Field(alias="Tên chủ")` để khớp thẳng key tiếng Việt có dấu trong dữ liệu OCR gốc, và giữ kiểu **lỏng** (`str | float | int | None`, hoặc `bool | str | int | float | None` cho field dạng bool - alias `_LOOSE_BOOL`) cho mọi trường vì OCR trả về không đồng nhất (có dòng `"Số tầng": "02"` dạng chuỗi, có dòng `"Số tầng": 4` dạng số, có dòng `""`; tương tự `"Sử dụng chung": false` dòng này nhưng `""` dòng khác). **Việc ép kiểu/làm sạch là trách nhiệm của resolver (xem `resolvers/support.py::to_bool`/`to_int`/`to_float`), không phải của lớp model/ingestion.**

> ⚠ Đã có sự cố thật (2026-08-03, xem `lich-su-phat-trien.md`): `su_dung_chung` từng khai báo `bool | None` (strict) - khi test với dữ liệu ngoài `00004.xlsx`, OCR trả `""` khiến `RawRecord.model_validate` raise exception, crash toàn bộ file thay vì chỉ 1 dòng. **Không bao giờ khai báo field lấy từ `ai_*` là kiểu strict** (kể cả khi "về mặt logic phải là bool/int"), luôn dùng `_LOOSE`/`_LOOSE_BOOL` hoặc tương đương.

## `payload.py`

Các model đặt tên **trùng PascalCase với `payload.json`** (`DonDangKyInfo`, `ThuaDat`, `DaMucDich`, `Nha`, `GiayChungNhan`/`GiayChungNhanInfo`, `HoSoQuet`, `Payload`) để `payload.model_dump(mode="json")` xuất ra đúng cấu trúc đích mà không cần alias.

> Lưu ý đặt tên: field `Payload.DonDangKy` có kiểu `DonDangKyInfo` (không phải `DonDangKy`) - nếu đặt trùng tên field và tên type, pydantic v2 báo lỗi `PydanticUserError: field name clashing with type annotation` (do `from __future__ import annotations` làm annotation được resolve trong namespace của chính class). Cùng lý do đó, wrapper `GiayChungNhan` (Id, PhapNhanId, ThuaDatIds...) có field lồng bên trong tên là `GiayChungNhan` nhưng kiểu là `GiayChungNhanInfo`.

**`ChuSuDungSoHuu`** là kiểu **discriminated union**: `LoaiDoiTuong` (int) quyết định field `Data*` nào được điền.

```python
class ChuSuDungSoHuu(_PayloadModel):
    Id: str | None = None
    LoaiDoiTuong: int | None = None
    DataVoChong: VoChongData | None = None       # LoaiDoiTuong == 3 ("Vợ chồng")
    DataCaNhan: DataCaNhanInfo | None = None      # LoaiDoiTuong == 1 ("Cá nhân")


class VoChongData(_PayloadModel):
    Id: str | None = None            # == ChuSuDungSoHuu.Id (theo payload mau)
    NguoiThuNhat: NguoiSoHuu = NguoiSoHuu()
    NguoiThuHai: NguoiSoHuu = NguoiSoHuu()


class NguoiSoHuu(_PayloadModel):
    Id, HoTen, NamSinh, GioiTinh, LoaiGiayTo, SoGiayTo,
    NgayCapGiayToISO8601, NoiCapGiayTo, DiaChi, DaChet


class DataCaNhanInfo(_PayloadModel):
    Id, HoTen, LoaiGiayTo, SoGiayTo, DiaChi, DaChet
```

Xác nhận đến nay: `LoaiDoiTuong = 3` = "Vợ chồng" (2026-08-01), `LoaiDoiTuong = 1` = "Cá nhân" (2026-08-01, cùng lúc thêm `CaNhanResolver` - xem [resolvers.md](resolvers.md) và [lich-su-phat-trien.md](../lich-su-phat-trien.md)). Các mã khác (Thừa kế...) và field `Data*` tương ứng **chưa được cung cấp** - `ChuSuDungSoHuu` vẫn giữ `extra="allow"` để không vỡ nếu dữ liệu tương lai có thêm field lạ trước khi ta model hóa chính thức.

**Lưu ý**: `DataCaNhanInfo` là DTO riêng của backend, **không phải bản rút gọn của `NguoiSoHuu`** dù trông giống - nó thiếu hẳn `NamSinh`, `GioiTinh`, `NgayCapGiayToISO8601`, `NoiCapGiayTo`. Giữ 2 class Pydantic riêng biệt để phản ánh đúng 2 DTO riêng biệt phía backend; chỉ hợp nhất nếu có xác nhận sau này, không suy đoán trước.

## Mở rộng

- Thêm field mới vào payload đích -> sửa `payload.py`, các resolver liên quan, và assertion trong golden test.
- Phát hiện thêm key OCR chưa được model hóa -> thêm field vào sub-model tương ứng trong `raw_record.py` (dùng `Field(alias=...)` nếu key có tiếng Việt có dấu).
