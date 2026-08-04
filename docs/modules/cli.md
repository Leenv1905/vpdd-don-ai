# Module `cli`

Vị trí: `src/land_normalizer/cli.py`, `src/land_normalizer/__main__.py`

## Mục đích

Công cụ dev để chạy pipeline trên file Excel mẫu mà không cần API - phục vụ đúng giai đoạn hiện tại ("dùng Excel để phát triển"). Khi có API, module này **không bị thay thế** - vẫn hữu ích để chạy lại toàn bộ dữ liệu lịch sử/kiểm thử hàng loạt, chỉ là không còn là đường dẫn chính đưa dữ liệu vào hệ thống production.

## Cách dùng

```
python -m land_normalizer run --input data/raw/00004.xlsx --out data/out
```

Với mỗi `so_gcn`: ghi 1 file `data/out/<so_gcn>.json` (payload), in ra danh sách field đã resolve / còn thiếu. Cuối cùng in tổng số bản ghi đã xử lý và toàn bộ field đang có resolver - đây là cách nhanh nhất để xem **coverage nghiệp vụ hiện tại** trên dữ liệu thật mà không cần đọc code.

## Mở rộng

Thêm subcommand mới bằng cách thêm 1 `sub.add_parser(...)` trong `main()`, theo đúng mẫu của subcommand `run`. Ví dụ dự kiến sau này: subcommand kiểm tra coverage tổng hợp trên nhiều file Excel, hoặc so sánh output với 1 payload kỳ vọng khác (mở rộng ý tưởng golden test thành công cụ dùng được ngoài `pytest`).
