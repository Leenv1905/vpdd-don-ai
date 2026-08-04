# Module `app` (UI Streamlit)

Vị trí: `app/streamlit_app.py`

## Mục đích

Công cụ dev/QA để **xem và test** payload sinh ra, không phải sản phẩm cuối và không nằm trong package `land_normalizer` (nó đứng ngoài nhìn vào pipeline, không phải logic nghiệp vụ). Đáp ứng đúng yêu cầu: chọn nguồn dữ liệu, tạo đơn cho toàn bộ dữ liệu hoặc 1 dòng riêng lẻ, xem kết quả.

Chạy: `streamlit run app/streamlit_app.py` (cần `pip install -e ".[ui]"` trước).

## Vì sao Streamlit thay vì FastAPI + HTML

Đã hỏi người dùng và chọn Streamlit vì đây là công cụ test/QA nội bộ, không nhằm thành production API - Streamlit gọi thẳng `pipeline.build_payload`/`grouping.group_by_so_gcn` (giống hệt cách `cli.py` làm), không cần dựng thêm lớp API. Khi có API thật (`ingestion/api_source.py`, xem [ingestion.md](ingestion.md)), UI này vẫn tiếp tục dùng được cho việc xem/test dữ liệu batch - không xung đột với hướng phát triển API.

## Luồng hoạt động

1. **Sidebar - nguồn dữ liệu**: chọn file `.xlsx` có sẵn trong `data/raw/` hoặc tải file mới (được lưu luôn vào `data/raw/` để dùng lại lần sau).
2. **Sidebar - tạo đơn**: 2 nút độc lập -
   - "Tạo đơn cho TOÀN BỘ dữ liệu" -> `build_payload` cho mọi `so_gcn` trong file.
   - "Tạo đơn cho dòng này" -> chỉ 1 `so_gcn` được chọn trong selectbox.
   Kết quả tích lũy trong `st.session_state` (theo tên file), có thể bấm "1 dòng" nhiều lần cho các GCN khác nhau mà không mất kết quả trước đó.
3. **Tab "Tổng quan"**: bảng coverage (`Đã resolve: X/Y`, field còn thiếu) cho mọi GCN đã tạo đơn.
4. **Tab "Chi tiết 1 GCN"**: dữ liệu nguồn thô (từng `attempt`, thu gọn mặc định), payload JSON đầy đủ (tải về được), và **log resolve từng field** - cột `Độ tin cậy`/`Nguồn`/`Ghi chú` lấy thẳng từ `FieldResult.confidence`/`source`/`note` đã có sẵn trong pipeline từ đầu dự án (ADR-004) - đây là nơi đầu tiên trong dự án thực sự "nhìn thấy bằng mắt" thiết kế truy vết đó.

## Cách test

`streamlit.testing.v1.AppTest` chạy THỰC SỰ script (khác `curl`, vốn chỉ thấy shell tĩnh vì Streamlit render qua websocket) - dùng để xác nhận không có exception khi bấm nút, vd:

```python
from streamlit.testing.v1 import AppTest

at = AppTest.from_file("app/streamlit_app.py", default_timeout=60)
at.run()
at.button[0].click().run()   # "Tạo đơn cho TOÀN BỘ dữ liệu"
assert not at.exception
```

Chưa viết thành pytest chính thức trong `tests/` (UI đổi nhanh theo nhu cầu xem dữ liệu, dùng `AppTest` thủ công khi sửa `app/streamlit_app.py` là đủ ở giai đoạn này) - cân nhắc thêm vào `tests/` nếu UI ổn định và phức tạp dần lên.

## Việc còn mở

- Tải lên file trùng tên sẽ ghi đè trực tiếp trong `data/raw/`, không cảnh báo.
- Chưa có cách xóa file khỏi `data/raw/` từ UI (phải xóa thủ công).
