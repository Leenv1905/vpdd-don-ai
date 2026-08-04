# Module `resolvers`

Vị trí: `src/land_normalizer/resolvers/`

## Mục đích

Đây là nơi **toàn bộ tri thức nghiệp vụ đất đai sống** - mỗi field (hoặc nhóm field liên quan chặt) trong `payload.json` có 1 resolver riêng, viết/test/sửa độc lập với các field khác. Đây cũng là module sẽ phình to nhất và thay đổi thường xuyên nhất trong dự án khi tiêu chí nghiệp vụ được cung cấp dần.

## `base.py`

### `ResolverContext`

```python
@dataclass
class ResolverContext:
    attempts: list[RawRecord]   # TAT CA ban ghi nguon trung so_gcn, KHONG gom san
    processed_at: datetime
    lookups: dict[str, Any] = field(default_factory=dict)

    @property
    def so_gcn(self) -> str: ...
```

`attempts` luôn có ít nhất 1 phần tử. Resolver tự quyết định đọc attempt nào, gộp ra sao (xem ADR-002 trong [lich-su-phat-trien.md](../lich-su-phat-trien.md) và [grouping.md](grouping.md)). `lookups` dự trù cho việc bơm các bảng tra cứu nghiệp vụ (mã loại GCN, mã mục đích sử dụng đất...) vào resolver mà không phải hardcode import - hiện chưa dùng, sẽ điền khi có resolver cần tra bảng mã.

### `FieldResult`

```python
@dataclass
class FieldResult:
    value: Any
    confidence: float = 1.0   # 0..1
    source: str | None = None # vd "attempts[1].parcels_json[0].ma_xa" - de truy vet
    note: str | None = None
```

`FieldResult.missing(note=...)` là shortcut cho trường hợp không tìm được giá trị hợp lệ (`value=None, confidence=0.0`).

### `Resolver` (Protocol)

```python
class Resolver(Protocol):
    field_path: str  # "DonDangKy.XaId", "GiayChungNhans[].GiayChungNhan.NgayVaoSoISO8601"
    def resolve(self, ctx: ResolverContext) -> FieldResult: ...
```

**Giới hạn hiện tại**: `pipeline._apply_dotted_path` (xem [pipeline.md](pipeline.md)) hỗ trợ 2 dạng path: `Group.Field` (field đơn trong 1 object, vd `DonDangKy.XaId`) và path **không có dấu chấm** trỏ thẳng tới 1 field kiểu mảng của `Payload` (vd `ChuSuDungSoHuus` - 1 resolver trả về nguyên cả `list[ChuSuDungSoHuu]`, xem `chu_su_dung.py` bên dưới). **Vẫn chưa hỗ trợ** path có `[]` trỏ vào field nằm trong TỪNG PHẦN TỬ của 1 mảng nguồn (vd `ThuaDats[].DienTichPhapLy` - mỗi thửa đất nguồn sinh ra 1 phần tử `ThuaDat` khác nhau). Khi bắt đầu làm resolver cho `ThuaDats`/`Nhas`/`GiayChungNhans` cần thiết kế thêm cơ chế khác, xem mục "Việc còn mở" trong `pipeline.md`.

## `support.py`

- `first_non_empty(attempts, getter) -> (value, index)`: quét `attempts` đúng thứ tự, trả về giá trị không rỗng (không phải `None`/`""`/`[]`) đầu tiên `getter` tìm được, kèm chỉ số attempt (để đưa vào `FieldResult.source`). Đây là chiến lược gộp **đơn giản nhất và phổ biến nhất** nhưng không phải chiến lược duy nhất - field nào cần logic khác (ưu tiên `ai_ocr_status == "OK"`, hợp nhất danh sách thay vì chọn 1 giá trị...) thì viết trực tiếp trong resolver của field đó.
- `parse_vn_date(raw) -> str | None`: đổi ngày `"dd/mm/yyyy"` (định dạng phổ biến trong dữ liệu OCR) sang ISO8601. Đây là chuyển đổi **cơ học** (không cần quyết định nghiệp vụ - ngược lại với việc "lấy giá trị từ nguồn nào"), nên tách khỏi từng resolver để dùng chung. Trả `None` nếu không parse được, không raise.
- `to_int(raw) -> int | None`: ép giá trị OCR (`""`, số, hoặc chuỗi số) về `int`, `None` nếu không hợp lệ.

## Ví dụ resolver trả về nguyên 1 danh sách: `chu_su_dung.py` (`ChuSuDungSoHuus`, trường hợp "Vợ chồng")

`VoChongResolver` (`field_path = "ChuSuDungSoHuus"`) khác các resolver field-đơn ở chỗ nó tự dựng và trả về **nguyên cả danh sách** `list[ChuSuDungSoHuu]` (thường 0 hoặc 1 phần tử) thay vì 1 giá trị scalar - vì shape của `ChuSuDungSoHuu` (xem [models.md](models.md)) là 1 object lồng nhau phức tạp (`ChuSuDungSoHuu -> DataVoChong -> NguoiThuNhat/NguoiThuHai`) khó chia nhỏ thành nhiều resolver field-đơn mà không mất tính nhất quán (vd 2 người phải cùng sinh từ 1 nguồn nhất quán, không thể resolve độc lập).

Quy tắc nghiệp vụ đã cung cấp (2026-08-01, xem chi tiết + các giả định trong docstring đầu file `chu_su_dung.py`):

1. Ưu tiên OCR, đặc biệt OCR biến động/chủ cuối (`ai_chu_cuoi`) hơn chủ sử dụng trên GCN gốc (`ai_chu_su_dung`).
2. Thông tin giấy tờ ưu tiên CCCD (mới) hơn CMND (cũ).
3. Trùng họ tên giữa OCR và dữ liệu tự nhập (`chu_su_dung`) → ưu tiên lấy số giấy tờ theo CCCD mới (từ `chu_su_dung`).

Điểm thiết kế quan trọng: `ai_chu_su_dung` (có nhãn `"Loại đối tượng"` trên từng người) được dùng để **xác nhận** đây có phải trường hợp "Vợ chồng" hay không - **không suy đoán từ số lượng người**. Sau khi xác nhận, mới ưu tiên lấy **chi tiết** (tên, ngày sinh...) từ `ai_chu_cuoi` nếu đúng 2 người (quy tắc 1). Lý do tách 2 bước: nếu chỉ dựa vào "đếm số người trong `ai_chu_cuoi`", 2 đồng sở hữu không phải vợ chồng (anh em, đồng thừa kế...) có thể bị nhận nhầm thành vợ chồng.

Trường hợp biên đã kiểm chứng trên `00004.xlsx`:
- `ai_chu_su_dung` gộp 2 tên vào 1 item bằng chữ `"và"` (thay vì 2 item riêng, vd `so_gcn = 10101135259`) → `_split_vo_chong_names` tách ra. Trong dữ liệu mẫu, trường hợp này luôn có `ai_chu_cuoi` đầy đủ 2 người nên nhánh tách tên hiếm khi thực sự chạy - vẫn giữ lại vì dữ liệu tương lai (API) không đảm bảo luôn có chủ cuối.
- `so_gcn = BG 064902` có 4 người cùng gắn `"Vợ chồng"` trong `ai_chu_su_dung` (có thể là 2 thế hệ) nhưng `ai_chu_cuoi` có đúng 2 người → resolver dùng `ai_chu_cuoi`, không cần đoán ai thuộc cặp nào.
- `so_gcn = AC 421921`/`AC 421922` có `ai_chu_cuoi = []` → fallback đúng về 2 người gắn nhãn trong `ai_chu_su_dung`.

## Ví dụ resolver thứ 2 cùng field: `CaNhanResolver` (`LoaiDoiTuong = 1`, "Cá nhân")

Quy tắc: vẫn ưu tiên OCR/chủ cuối (giống quy tắc 1 của Vợ chồng), và trùng họ tên OCR/`chu_su_dung` thì ưu tiên CCCD mới (giống quy tắc 3) - áp cho 1 người thay vì 2. Ưu tiên: `ai_chu_cuoi` nếu có đúng 1 người → nếu không, fallback về `chu_su_dung` nếu có đúng 1 người (trường hợp GCN hoàn toàn không có OCR, vd `so_gcn = "CG 748902"` trong `00004.xlsx` - đúng ví dụ gốc người dùng cung cấp).

**Cố tình KHÔNG** dùng số lượng người gắn nhãn `"Cá nhân"` trong `ai_chu_su_dung` làm nguồn fallback (khác với Vợ chồng): nhãn "Cá nhân" có thể gắn cho nhiều người **lịch sử** không còn là chủ hiện tại (vd `so_gcn = 10101070103` có 4 người gắn "Cá nhân" trong GCN gốc nhưng chủ cuối thực tế chỉ có 1) - dùng số lượng đó làm tín hiệu sẽ không đáng tin như với Vợ chồng.

### Dispatcher: vì sao `ChuSuDungSoHuus` chỉ có 1 entry trong registry

`ResolverRegistry.register` raise lỗi nếu 2 resolver cùng `field_path` (xem [registry.md](registry.md)) - nhưng `ChuSuDungSoHuus` cần nhiều "loại đối tượng" (Vợ chồng, Cá nhân, sau này còn Thừa kế...) cùng có khả năng điền vào field này. Giải quyết bằng 1 resolver **dispatcher** (`ChuSuDungSoHuusResolver`) - thử từng loại theo thứ tự ưu tiên, trả kết quả đầu tiên khớp:

```python
@dataclass
class ChuSuDungSoHuusResolver:
    field_path: str = "ChuSuDungSoHuus"

    def resolve(self, ctx: ResolverContext) -> FieldResult:
        for resolver in (VoChongResolver(), CaNhanResolver()):
            result = resolver.resolve(ctx)
            if result.value is not None:
                return result
        return FieldResult.missing(...)

RESOLVERS = [ChuSuDungSoHuusResolver()]  # CHI dispatcher duoc dang ky
```

`VoChongResolver`/`CaNhanResolver` vẫn là class độc lập, test riêng (`tests/test_resolvers/test_chu_su_dung.py`) - chỉ không đăng ký trực tiếp vào registry nữa. Khi thêm `LoaiDoiTuong` mới, viết thêm 1 resolver con và thêm vào tuple trong dispatcher.

**Giới hạn đã biết**: dispatcher hiện chỉ trả kết quả **đầu tiên khớp**, chưa hỗ trợ 1 GCN có nhiều nhóm chủ sở hữu khác loại cùng lúc (vd vừa có 1 cá nhân vừa có 1 cặp vợ chồng đồng sở hữu) - chưa gặp trong `00004.xlsx`, sẽ mở rộng nếu cần.

## `thua_dat.py` (`ThuaDats`, gồm cả `DaMucDichs` lồng bên trong)

Quy tắc (2026-08-01): `DiaChi`/`SoHieuToBanDo`/`SoThuTuThua` ưu tiên dữ liệu người dùng nhập (`parcels_json`); `DienTich` và các thông tin khác (mục đích sử dụng...) lấy từ OCR (`ai_thua_dat`).

`ThuaDatsResolver` là whole-list resolver thứ 2 (sau `ChuSuDungSoHuusResolver`), nhưng khác ở chỗ **không cần dispatcher** - chỉ 1 loại đối tượng, không phân nhánh theo union.

Cách áp dụng:
1. `parcels_json` là nguồn CHỦ, quyết định có bao nhiêu thửa và danh tính từng thửa. Không có `parcels_json` → `missing` (không suy đoán số lượng/danh tính thửa từ OCR - cùng triết lý với `CaNhanResolver`).
2. Loại trùng `parcels_json` theo `ma_thua_dat` trước khi dựng `ThuaDat` - phát hiện thực tế trong `00004.xlsx`: 1 thửa có thể có 2 bản ghi `parcels_json` (2 lần chụp GPS/ảnh khác nhau, phân biệt bởi `so_thu_tu_gcn`), không phải 2 thửa khác nhau.
3. `ai_thua_dat` (OCR) khớp theo **vị trí (index)** với danh sách thửa đã loại trùng, chỉ để bổ sung `DienTich`/`DaMucDichs` - thửa nào không có OCR tương ứng vẫn giữ đủ `DiaChi`/`SoHieuToBanDo`/`SoThuTuThua`, chỉ thiếu phần OCR.
4. `DaMucDichs` dựng từ `ai_thua_dat[i].muc_dich_su_dung`, chỉ các field ánh xạ cơ học được (`KyHieuMucDich` ← "Loại mục đích", `SuDungChung` ← "Sử dụng chung", `NguonGocChiTiet` ← "Nguồn gốc chi tiết", `ThoiHanSuDungLauDai`/`ThoiHanSuDung` ← chuẩn hóa "Thời hạn sử dụng" bằng so sánh chuỗi = "lâu dài"). `LoaiMucDichSuDungDatId` cần bảng tra cứu mã (chưa có) → `None`.

**Xác nhận bằng ground-truth**: khác `ChuSuDungSoHuus`, `ThuaDats` trong `payload.json` mẫu ban đầu là dữ liệu đích THẬT (không phải placeholder) - golden test so khớp đầy đủ (trừ `Id` ngẫu nhiên của `DaMucDich`) khớp 100%, kể cả field phụ như `ThoiHanSuDungLauDai=false`.

## `nha.py` (`Nhas`)

Quy tắc (2026-08-01): lấy hoàn toàn từ OCR (`ai_tai_san`) - không có nguồn "người dùng nhập" riêng cho nhà (khác `ThuaDats`). Whole-list resolver đơn giản nhất trong 3 nhóm đã làm: mỗi item `ai_tai_san` sinh 1 `Nha`, không cần dedup hay khớp giữa 2 nguồn.

Chỉ 3 field có nguồn OCR trực tiếp: `SoTang` ("Số tầng", giữ nguyên định dạng chuỗi vd `"02"`), `DienTichSan` ("Diện tích sàn"), `DienTichXayDung` ("Diện tích xây dựng"). Tất cả field còn lại (`SoNha`, `DienTichSuDung`, `DienTichSoHuuChung`, `DienTichSoHuuRieng`, `NamXayDung`, `NamHoanThanh`, `LoaiTaiSanNhaId`, `LoaiCapNhaId`) không có field OCR tương ứng trong `00004.xlsx` (2 mã `LoaiId` cần bảng tra cứu chưa có, giống `LoaiMucDichSuDungDatId`) → để `None`. Golden test xác nhận khớp 100% với `payload.json` mẫu.

## `giay_chung_nhan.py` (`GiayChungNhans`)

Whole-list resolver thứ 4, nhưng luôn tạo **đúng 1 phần tử** (không như `ThuaDats`/`Nhas` - 1 GCN chỉ có 1 giấy chứng nhận). Không có cả `so_gcn` lẫn `ai_gcn_so_phat_hanh` (OCR "Số phát hành") ở bất kỳ attempt nào → `missing` (thực tế gần như không xảy ra vì `so_gcn` là field bắt buộc).

**Nguồn `SoHieuGiayChungNhan`** (đổi 2026-08-03, xem [lich-su-phat-trien.md](../lich-su-phat-trien.md)): **`so_gcn`**, KHÔNG phải OCR. Ban đầu dùng `ai_gcn_so_phat_hanh` (OCR "Số phát hành"), nhưng khảo sát 1 file dữ liệu thật 2231 dòng cho thấy field OCR này rỗng ~14% và **khác `so_gcn` tới ~37% khi cả 2 cùng có** (OCR thường nhiễu: thiếu/thừa tiền tố chữ, đọc nhầm sang văn bản khác). Chỉ fallback về OCR khi `so_gcn` rỗng. Khi cả 2 có nhưng khác nhau, vẫn dùng `so_gcn`, ghi giá trị OCR khác biệt vào `FieldResult.note` để review (không im lặng bỏ qua).

**Phân loại "Loại GCN"** (quy tắc 2026-08-01) dựa trên định dạng `SoHieuGiayChungNhan` (nay là `so_gcn`, xem trên) và ngày cấp (`ai_gcn_ngay_cap`):

| Định dạng số hiệu | Điều kiện ngày cấp | Loại |
|---|---|---|
| 1 chữ cái + 6 số | - | Luật Đất Đai 1993 |
| 2 chữ cái, bắt đầu `'A'` (AB, AC...) + 6 số | - | Luật Đất Đai 2003 |
| 2 chữ cái, KHÔNG bắt đầu `'A'` (BC, BG...) + 6 số | trước 01/07/2014 | NĐ 88/NĐ-CP |
| (cùng định dạng trên) | từ 01/07/2014 | NĐ 43/NĐ-CP |
| 11 chữ số | trước 06/09/2006 | NĐ 60/NĐ-CP |
| 15 chữ số | từ 06/09/2006 | NĐ 90/NĐ-CP |

Không khớp mẫu nào (vd số hiệu toàn số nhưng không phải 11/15 chữ số, hoặc thiếu ngày cấp để phân biệt NĐ 88/43 hay NĐ 60/90) → để `TenLoaiGiayChungNhan`/`LoaiGiayChungNhanId`/`MaLoaiGiayChungNhan` là `None`, không đoán. Dữ liệu OCR thật có khoảng trắng giữa phần chữ và phần số (vd `"AE 993401"`) - hàm phân loại bỏ qua khoảng trắng trước khi so khớp.

**Bảng tra cứu `LoaiGiayChungNhanId`/`MaLoaiGiayChungNhan`**: CHỈ Nghị định 90 có giá trị xác nhận qua ví dụ thật (`LoaiGiayChungNhanId=4`, `MaLoaiGiayChungNhan="GCN QSD NHÀ Ở VÀ QSD ĐẤT Ở 90"`). 5 loại còn lại chỉ điền `TenLoaiGiayChungNhan` (theo đúng văn bản người dùng mô tả), 2 field mã còn lại để `None`.

**⚠ Mâu thuẫn với `payload.json` mẫu ban đầu - CẦN XÁC NHẬN LẠI**: GCN `10101070103` có số hiệu 11 số + ngày cấp trước 06/09/2006 → theo đúng bảng trên phải là **NĐ 60**, nhưng payload mẫu ghi **NĐ 90**. Cũng phát hiện `SoVaoSo` nguồn thực khác `null` so với mẫu. Resolver ưu tiên tuân theo quy tắc mới thay vì mẫu cũ (xem lý do đầy đủ trong docstring đầu `giay_chung_nhan.py` và [lich-su-phat-trien.md](../lich-su-phat-trien.md)). (`so_gcn` của GCN này trùng `ai_gcn_so_phat_hanh` nên việc đổi nguồn ở trên không ảnh hưởng kết luận mâu thuẫn này.)

**Giới hạn kiến trúc chưa xử lý**: `PhapNhanId`, `ThuaDatIds`, `DaMucDichIds`, `NhaIds` cần tham chiếu tới các object ĐÃ RESOLVE ở nơi khác trong cùng payload (khác `ThuaDats`/`Nhas`/`ChuSuDungSoHuus` - các nhóm này chỉ đọc `RawRecord`). `ResolverContext` hiện không mang payload đang được dựng, nên chưa làm được - xem chi tiết trong docstring `giay_chung_nhan.py`.

## Ví dụ đầy đủ: `don_dang_ky.py`

```python
@dataclass
class XaIdResolver:
    field_path: str = "DonDangKy.XaId"

    def resolve(self, ctx: ResolverContext) -> FieldResult:
        value, idx = first_non_empty(
            ctx.attempts,
            lambda r: r.parcels_json[0].ma_xa if r.parcels_json else None,
        )
        if value is None:
            return FieldResult.missing(note="Khong co parcels_json[0].ma_xa o bat ky attempt nao")
        return FieldResult(value=value, confidence=1.0, source=f"attempts[{idx}].parcels_json[0].ma_xa")
```

`NgayDangKyResolver` là ví dụ resolver **không đọc từ nguồn OCR/thu thập** mà tính từ `ctx.processed_at` (ngày hệ thống xử lý bản ghi) - minh họa rằng không phải field nào cũng là "trích xuất", có field là "phát sinh".

## Quy trình thêm 1 resolver mới

1. Nhận tiêu chí nghiệp vụ cho field (nguồn ưu tiên, cách xử lý khi thiếu/mâu thuẫn dữ liệu).
2. Viết class resolver trong `resolvers/<nhom_field>.py` (nhóm theo đối tượng đích: `don_dang_ky.py`, `thua_dat.py`, `nha.py`, `giay_chung_nhan.py`, `chu_su_dung.py`...).
3. Đăng ký trong `RESOLVERS` (list ở cuối file) rồi trong `registry.build_default_registry()` (xem [registry.md](registry.md)).
4. Viết unit test riêng (`tests/test_resolvers/test_<nhom>.py`), nhất định test cả trường hợp thiếu dữ liệu (`FieldResult.missing`) và trường hợp nhiều attempts mâu thuẫn nhau.
5. Thêm assertion cho field đó vào `tests/test_pipeline_golden.py`.
