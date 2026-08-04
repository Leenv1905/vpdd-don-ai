# Module `pipeline`

Vị trí: `src/land_normalizer/pipeline.py`

## Mục đích

Lắp ráp toàn bộ luồng: `RawRecord` (từ bất kỳ nguồn nào) -> `Payload`. Đây là hàm nền dùng chung cho cả CLI dev (đọc Excel) lẫn API handler sau này (nhận 1 request) - bản thân module này **không import gì từ `ingestion`**.

## `build_payload`

```python
def build_payload(
    attempts: list[RawRecord],   # tat ca ban ghi nguon trung 1 so_gcn
    registry: ResolverRegistry,
    processed_at: datetime | None = None,
) -> BuildResult: ...
```

Với mỗi `field_path` đã đăng ký trong `registry`, gọi `resolver.resolve(ctx)` (với `ctx.attempts = attempts`), rồi ghi `result.value` vào đúng vị trí trong `Payload` qua `_apply_dotted_path`. Trả về `BuildResult(so_gcn, payload, resolutions)` - `resolutions` là log đầy đủ (field nào resolve ra gì, từ đâu), `BuildResult.missing_fields` liệt kê field có `value is None`.

## `_apply_dotted_path`

Set giá trị vào payload theo path dạng `"Group.Field"` (vd `"DonDangKy.XaId"` -> `payload.DonDangKy.XaId = value`).

**Giới hạn đã biết**: path chứa `[]` (1 resolver chỉ muốn set 1 field NẰM TRONG từng phần tử của 1 mảng, vd chỉ set `ThuaDats[].DienTichPhapLy` trong khi 1 resolver khác set `ThuaDats[].DiaChi`) sẽ raise `NotImplementedError` tường minh - **cố tình chưa cài**. Path không có dấu chấm trỏ thẳng 1 field mảng của `Payload` (vd `"ThuaDats"`, `"ChuSuDungSoHuus"`) thì **đã hỗ trợ tốt** - xem "Whole-list resolver" bên dưới, đây hóa ra là pattern đủ dùng cho mọi field mảng trực tiếp của `Payload` mà không cần cơ chế `[]` nói trên.

## `run_from_records`

```python
def run_from_records(
    records: Iterable[RawRecord],
    registry: ResolverRegistry | None = None,
    processed_at: datetime | None = None,
) -> Iterator[BuildResult]: ...
```

Gom `records` theo `so_gcn` (`grouping.group_by_so_gcn` - **không loại bỏ attempt nào**, xem [grouping.md](grouping.md)), rồi gọi `build_payload` cho từng nhóm. Đây là entrypoint mà cả `cli.py` lẫn API handler tương lai đều gọi.

## Whole-list resolver: pattern dùng cho các nhóm dạng mảng (`ThuaDats`, `ChuSuDungSoHuus`)

`DonDangKy` là object đơn (1-1 với payload) nên `Group.Field` là đủ. Nhưng `ThuaDats`, `ChuSuDungSoHuus`, `Nhas`, `GiayChungNhans` là **mảng có số lượng phần tử động**, phụ thuộc dữ liệu nguồn (vd số thửa đất nhắc tới trong `parcels_json` của 1 GCN).

Giải pháp đã áp dụng (cho `ChuSuDungSoHuus` - xem [resolvers.md](resolvers.md) - và `ThuaDats` - xem `resolvers/thua_dat.py`): resolver KHÔNG set từng field lẻ, mà **tự dựng nguyên `list[TargetModel]`** (kể cả object lồng bên trong, vd `DaMucDichs` lồng trong từng `ThuaDat`) rồi trả `FieldResult(value=danh_sach_do)`. Vì `field_path` cho các nhóm này không có dấu chấm (`"ThuaDats"`, `"ChuSuDungSoHuus"`), `_apply_dotted_path` chỉ đơn giản `setattr(payload, "ThuaDats", value)` - không cần cơ chế gì thêm. Đây là pattern đã dùng 2 lần, xác nhận là cách chuẩn cho `Nhas`/`GiayChungNhans` sau này, trừ khi phát sinh nhu cầu thực sự cần nhiều resolver ĐỘC LẬP cùng ghi vào các field khác nhau của CÙNG 1 phần tử mảng (khi đó mới cần cơ chế `[]` chưa cài).

Mỗi resolver kiểu này phải tự trả lời 2 câu hỏi mà field đơn không có:
- **Bao nhiêu phần tử?** - do 1 nguồn "chủ" quyết định (`ThuaDats`: số lượng thửa phân biệt trong `parcels_json`; `ChuSuDungSoHuus`: số người xác định được qua nhãn/chủ cuối). Nguồn phụ (OCR) chỉ được dùng để BỔ SUNG chi tiết cho các phần tử đã có danh tính từ nguồn chủ, khớp theo vị trí (index) - không dùng để tự ý tạo thêm phần tử.
- **Id sinh ra thế nào?** - đã xác nhận `ThuaDat.Id` lấy thẳng từ `parcels_json[i].ma_thua_dat` (do hệ thống thu thập sinh sẵn), còn `DaMucDich.Id`, `ChuSuDungSoHuu.Id`/`NguoiSoHuu.Id`/`DataCaNhan.Id` đều sinh UUID mới (không có nguồn). `Nha.Id`/`GiayChungNhan.Id` chưa xác nhận - đừng suy đoán theo `ThuaDat.Id`, kiểm tra dữ liệu mẫu tương ứng khi làm tới nhóm đó.
