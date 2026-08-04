# Tổng quan kỹ thuật - land-normalizer

> Mục lục tài liệu: file này (tổng quan + phân tích kỹ thuật) · [lich-su-phat-trien.md](lich-su-phat-trien.md) (nhật ký quyết định) · [modules/](modules/) (tài liệu chi tiết từng module).
>
> Hướng dẫn cài đặt/chạy nhanh: xem [README.md ở gốc dự án](../README.md).

## 1. Bài toán

Hệ thống số hóa đất đai nhận dữ liệu từ 2 nguồn cho mỗi Giấy chứng nhận quyền sử dụng đất (GCN):

1. **Thu thập thực địa** - nhân viên đến hiện trường nhập tay: chủ sử dụng, tọa độ GPS thửa đất, địa chỉ chi tiết... (`chu_su_dung`, `parcels_json`, `dia_chi_chi_tiet`).
2. **OCR ảnh chụp GCN** - đọc tự động từ ảnh giấy chứng nhận: số phát hành, ngày cấp, chủ sở hữu ghi trên giấy, thửa đất, tài sản gắn liền, lịch sử biến động (`ai_gcn_*`, `ai_chu_su_dung`, `ai_thua_dat`, `ai_tai_san`, `ai_bien_dong`...).

Hai nguồn này phải được **chuẩn hóa và suy luận** thành 1 payload cố định (`payload.json`) mà backend (.NET, dựa trên các thông báo lỗi `System.Guid`/validation quan sát được trong dữ liệu mẫu) chấp nhận.

Ba đặc điểm của bài toán quyết định toàn bộ kiến trúc:

| Đặc điểm | Hệ quả kiến trúc |
|---|---|
| Mỗi field đích có quy tắc nghiệp vụ khác nhau (field này copy thẳng, field kia phải tra bảng mã, field khác phải suy luận từ văn bản tự do) | Không thể dùng 1 hàm map chung. Cần **1 resolver độc lập cho mỗi field**, có thể viết/sửa/test riêng lẻ. |
| Một GCN có thể được OCR/nộp đơn **nhiều lần**, mỗi lần dữ liệu đầy đủ khác nhau (lần này thiếu trường A nhưng có trường B, lần khác thì ngược lại) | **Không được gộp/loại bỏ bản ghi nào trước khi resolve.** Việc "lấy giá trị từ lần nào" là quyết định của từng field, không phải quyết định một lần cho toàn bộ bản ghi. Xem [ADR-002](lich-su-phat-trien.md) và [modules/grouping.md](modules/grouping.md). |
| Hiện tại nạp dữ liệu qua file Excel xuất từ hệ thống thu thập, nhưng **sẽ được thay bằng API** nhận trực tiếp dữ liệu thu thập + OCR | Input contract (`RawRecord`) phải độc lập với Excel. Excel chỉ là 1 adapter tạm thời, không rò rỉ chi tiết (số dòng, số cột...) vào phần lõi. Xem [ADR-001](lich-su-phat-trien.md) và [modules/ingestion.md](modules/ingestion.md). |

## 2. Kiến trúc tổng thể

Kiểu kiến trúc: **ports & adapters (hexagonal)**. Phần lõi (`grouping/`, `resolvers/`, `registry.py`, `pipeline.py`, `models/`) không biết dữ liệu đến từ Excel hay HTTP API; nó chỉ nói chuyện với `RawRecord` (input contract) và `Payload` (output contract).

```
                    ┌───────────────────────────┐
                    │        ingestion/         │   <- lop duy nhat "biet" nguon du lieu
                    │  ExcelSourceAdapter (nay)  │
                    │  ApiSourceAdapter (sau)    │
                    └─────────────┬─────────────┘
                                  │ Iterator[RawRecord]
                                  v
                    ┌───────────────────────────┐
                    │   grouping.group_by_so_gcn │   <- chi gom theo so_gcn, KHONG chon/loai
                    └─────────────┬─────────────┘
                                  │ dict[so_gcn, list[RawRecord]]  (attempts)
                                  v
                    ┌───────────────────────────┐
                    │   pipeline.build_payload   │
                    │     (cho tung so_gcn)      │
                    └─────────────┬─────────────┘
                                  │ ResolverContext(attempts, processed_at)
                                  v
              ┌───────────────────────────────────────┐
              │   registry -> N resolver (1/field)     │
              │   moi resolver tu doc attempts, tu      │
              │   quyet dinh lay/gop du lieu tu dau      │
              └─────────────────┬───────────────────────┘
                                  │ FieldResult (value, confidence, source)
                                  v
                    ┌───────────────────────────┐
                    │   Payload (khop payload.json)│
                    └───────────────────────────┘
```

Nguyên tắc dòng phụ thuộc: `ingestion` phụ thuộc `models`; `resolvers`/`pipeline` phụ thuộc `models`; **không chiều ngược lại**. `models/raw_record.py` và `models/payload.py` là 2 hợp đồng ổn định nhất trong dự án - mọi thay đổi ở đây ảnh hưởng toàn bộ hệ thống nên cần cân nhắc kỹ.

## 3. Các quyết định thiết kế chính

Xem đầy đủ lý do và ngày quyết định tại [lich-su-phat-trien.md](lich-su-phat-trien.md). Tóm tắt:

- **ADR-001 - Input contract tách khỏi nguồn dữ liệu**: `RawRecord` mô phỏng đúng hình dạng dữ liệu thu thập+OCR (không phải hình dạng file Excel). `ExcelSourceAdapter` là adapter duy nhất biết về Excel; API sau này chỉ cần thêm 1 adapter mới cùng implement `SourceAdapter`.
- **ADR-002 - Không gộp sớm các lần OCR trùng GCN**: `ResolverContext` mang `attempts: list[RawRecord]` thay vì 1 bản ghi đã chọn sẵn, để mỗi resolver tự quyết định cách lấy/gộp dữ liệu qua nhiều lần OCR mà không đánh mất thông tin đúng từ lần bị "loại".
- **ADR-003 - Resolver theo field, đăng ký tường minh**: mỗi field/nhóm field có 1 class resolver, đăng ký thủ công trong `registry.py` (không dùng auto-discovery) để luôn biết rõ field nào đã có quy tắc, field nào chưa.
- **ADR-004 - Truy vết nguồn gốc giá trị**: mọi resolver trả về `FieldResult(value, confidence, source, note)` thay vì giá trị thô, để biết field lấy từ đâu và có thể review khi cần.
- **ADR-005 - Xác nhận loại quan hệ bằng nhãn nguồn, không suy đoán từ số lượng**: với `ChuSuDungSoHuus`, chỉ coi 1 GCN là "Vợ chồng" khi có nhãn `"Loại đối tượng": "Vợ chồng"` từ OCR, không suy đoán từ việc "có đúng 2 người" (2 đồng thừa kế/anh em cũng có thể là 2 người).
- **ADR-006 - Dispatcher cho field có nhiều "loại" cùng ghi vào 1 danh sách**: `ChuSuDungSoHuus` là discriminated union theo `LoaiDoiTuong`, mỗi loại (Vợ chồng, Cá nhân...) có 1 resolver riêng để test độc lập, nhưng chỉ 1 resolver dispatcher (`ChuSuDungSoHuusResolver`) được đăng ký vào registry - nó thử từng loại theo thứ tự, trả về kết quả đầu tiên khớp. Giữ nguyên nguyên tắc "1 field_path = 1 entry trong registry".
- **Xác nhận (không phải ADR mới)**: pattern "whole-list resolver" (1 resolver tự dựng nguyên `list[...]` cho 1 field mảng trực tiếp của `Payload`, field_path không có `.`/`[]`) đã dùng cho `ChuSuDungSoHuus`, nay dùng lại y hệt cho `ThuaDats` - xác nhận đây là pattern chuẩn cho các nhóm còn lại (`Nhas`, `GiayChungNhans`), không cần cơ chế pipeline mới.

## 4. Trạng thái hiện tại

Chạy `python -m land_normalizer run --input data/raw/00004.xlsx --out data/out` để xem coverage thực tế (số field đã có resolver / tổng, danh sách field còn thiếu cho từng GCN).

Tại thời điểm viết tài liệu này:
- `DonDangKy.XaId`, `DonDangKy.NgayDangKyISO8601` - đã có resolver.
- `ChuSuDungSoHuus` - đã có resolver cho **"Vợ chồng"** (`LoaiDoiTuong = 3`) và **"Cá nhân"** (`LoaiDoiTuong = 1`, đúng 1 chủ) - xem [modules/resolvers.md](modules/resolvers.md). Coverage trên `00004.xlsx`: 35/43 GCN. Các trường hợp còn lại (nhiều đồng sở hữu không phải vợ chồng, các `LoaiDoiTuong` khác như Thừa kế) chưa có quy tắc.
- `ThuaDats` (gồm cả `DaMucDichs` lồng bên trong) - đã có resolver: danh tính thửa (địa chỉ, số tờ, số thửa) từ dữ liệu người dùng nhập, diện tích + thông tin khác từ OCR. Coverage: 41/43 GCN. Khớp hoàn toàn với ground-truth thật trong `payload.json` mẫu ban đầu (golden test).
- `Nhas` - đã có resolver, lấy hoàn toàn từ OCR (`ai_tai_san`), không có nguồn người dùng nhập riêng. Coverage: 41/43 GCN. Cũng khớp hoàn toàn với ground-truth thật (golden test).
- `GiayChungNhans` - đã có resolver, gồm cả logic phân loại "Loại GCN" theo 6 quy tắc (định dạng số hiệu + ngày cấp). `SoHieuGiayChungNhan` lấy từ `so_gcn` (không phải OCR - đổi 2026-08-03 sau khi phát hiện OCR `ai_gcn_so_phat_hanh` sai/rỗng rất thường xuyên trên dữ liệu thật, xem [lich-su-phat-trien.md](lich-su-phat-trien.md)). **Còn 2 mâu thuẫn với `payload.json` mẫu ban đầu cần xác nhận lại** (phân loại Loại GCN NĐ60 vs NĐ90, và `SoVaoSo`). `PhapNhanId`/`ThuaDatIds`/`DaMucDichIds`/`NhaIds` chưa resolve (cần liên kết chéo sang object khác trong cùng payload - giới hạn kiến trúc hiện tại, xem `resolvers/giay_chung_nhan.py`).
- Các field còn lại của `DonDangKy` (`MaDonDangKy`, `GhiChu`) **chưa có resolver**.

## 5. Tài liệu module

| Module | Vai trò |
|---|---|
| [modules/models.md](modules/models.md) | Input/output contract (`RawRecord`, `Payload`) |
| [modules/ingestion.md](modules/ingestion.md) | Nạp dữ liệu từ Excel (và API sau này) |
| [modules/grouping.md](modules/grouping.md) | Gom các attempt cùng `so_gcn` |
| [modules/resolvers.md](modules/resolvers.md) | Pattern resolver theo field |
| [modules/registry.md](modules/registry.md) | Đăng ký resolver |
| [modules/pipeline.md](modules/pipeline.md) | Lắp ráp toàn bộ luồng |
| [modules/cli.md](modules/cli.md) | Công cụ dev chạy trên Excel |
| [modules/app.md](modules/app.md) | UI Streamlit xem & test payload |
