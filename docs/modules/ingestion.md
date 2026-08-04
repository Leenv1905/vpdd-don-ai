# Module `ingestion`

Vị trí: `src/land_normalizer/ingestion/`

## Mục đích

Là lớp **duy nhất** trong dự án được phép biết dữ liệu đến từ đâu (file Excel hôm nay, HTTP API sau này). Mọi adapter đều implement chung 1 interface và trả về `RawRecord` (xem [models.md](models.md)) - phần lõi (`grouping`, `resolvers`, `pipeline`) không bao giờ import trực tiếp từ `ingestion`.

## `base.py` - `SourceAdapter`

```python
class SourceAdapter(Protocol):
    def iter_records(self) -> Iterator[RawRecord]: ...
```

Không lọc/gộp theo `so_gcn` ở đây - việc đó thuộc về `grouping` (xem [grouping.md](grouping.md)).

## `excel_source.py` - `ExcelSourceAdapter`

Đọc file Excel xuất từ hệ thống thu thập (định dạng như `00004.xlsx`):

- Hàng 1: nhãn hiển thị tiếng Việt (bỏ qua).
- Hàng 2: **tên key thật**, khớp thẳng với tên field trong `RawRecord` (vd `parcels_json`, `ai_thua_dat`...).
- Hàng 3 trở đi: dữ liệu, mỗi dòng 1 bản ghi. Một số cột chứa chuỗi JSON (`chu_su_dung`, `parcels_json`, `ai_chu_su_dung`, `ai_chu_cuoi`, `ai_thua_dat`, `ai_tai_san`, `ai_bien_dong`, `gcn_paths`, `nguoi_gui`) được `json.loads` trước khi đưa vào `RawRecord.model_validate`.

Dòng không có `so_gcn` bị bỏ qua (coi là dòng trống). Mỗi bản ghi được gắn `source_row_ref` (vd `"00004.xlsx#row4"`) để debug/truy vết, **không** thuộc payload đích.

Parse JSON lỗi -> log warning, coi như rỗng (`None`/`[]`), không raise exception làm dừng cả batch - 1 dòng lỗi không được phép chặn xử lý các dòng khác.

Cùng nguyên tắc đó áp dụng cho `RawRecord.model_validate`: nếu dữ liệu 1 dòng vi phạm `RawRecord` (vd field kỳ vọng bool nhưng OCR trả về chuỗi lạ - đã xảy ra thật, xem `lich-su-phat-trien.md` mục "Sửa lỗi: crash toàn bộ file"), `iter_records` bắt `pydantic.ValidationError`, log warning kèm `so_gcn`, và **bỏ qua dòng đó** thay vì để exception văng lên làm mất kết quả của mọi dòng khác trong file.

## Kế hoạch: `api_source.py` (chưa triển khai)

Khi có API thật nhận dữ liệu thu thập+OCR trực tiếp (không qua Excel):

1. Thêm `ingestion/api_source.py`, implement `SourceAdapter` (hoặc đơn giản hơn: 1 hàm `request_to_raw_record(body: dict) -> RawRecord` được gọi trực tiếp trong route handler, vì API thường xử lý 1 request = 1 bản ghi chứ không phải 1 batch).
2. `RawRecord` được thiết kế bám sát cấu trúc `ai_*`/`chu_su_dung`/`parcels_json` nên khả năng phải sửa contract khi có API thật là thấp - nhưng vẫn cần đối chiếu lại field-by-field với API contract thật khi nó được định nghĩa.
3. Route handler gọi thẳng `pipeline.build_payload([record], registry, processed_at=now())` - **không** dùng `ExcelSourceAdapter`. Có dùng `grouping.group_by_so_gcn` hay không tùy việc API có khái niệm "gửi lại/OCR lại nhiều lần cho cùng 1 GCN" hay không (nếu có, cần load lại các attempt trước đó từ nơi lưu trữ, không chỉ dựa vào request hiện tại).

## Mở rộng

- Thêm nguồn dữ liệu mới (vd CSV, message queue) -> thêm 1 adapter mới implement `SourceAdapter`, không sửa gì trong `ingestion/base.py` hay các module khác.
