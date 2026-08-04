# Lịch sử phát triển

Nhật ký các mốc phát triển và quyết định thiết kế (ADR rút gọn). Mỗi entry ghi: đã làm gì, quyết định + lý do, việc còn để mở. Cập nhật entry mới **ngay sau khi** hoàn thành một đơn vị công việc (không dồn lại viết sau).

---

## 2026-08-01 - Khởi tạo scaffold dự án

**Bối cảnh**: cần 1 module chuẩn hóa dữ liệu đất đai (thu thập thực địa + OCR ảnh GCN) về `payload.json` chuẩn. Nghiệp vụ nhặt dữ liệu khác nhau theo từng field, sẽ được cung cấp dần trong quá trình xây dựng. Giai đoạn đầu dùng file Excel mẫu (`00004.xlsx`) để phát triển, nhưng đích cuối là nhận dữ liệu qua API.

**Đã làm**:
- Phân tích 2 file mẫu (`00004.xlsx` - 43 bản ghi thu thập+OCR, `payload.json` - 1 payload đích đã map tay cho GCN `10101070103`) để hiểu hình dạng dữ liệu nguồn và đích.
- Dựng khung dự án Python (`pydantic` v2, `openpyxl`, `pytest`).
- Định nghĩa `models/raw_record.py` (input contract) và `models/payload.py` (output contract, khớp 1:1 `payload.json`).
- Dựng `ingestion/ExcelSourceAdapter`, `resolvers/` (pattern resolver theo field), `registry.py`, `pipeline.py`, `cli.py`.
- Viết resolver mẫu đầu tiên (`DonDangKy.XaId`, `DonDangKy.NgayDangKyISO8601`) + golden test dùng đúng cặp file mẫu.

### ADR-001 - Input contract (`RawRecord`) tách khỏi nguồn dữ liệu (Excel)

**Quyết định**: `RawRecord` mô phỏng đúng hình dạng dữ liệu thu thập+OCR (các key `ai_*`, `chu_su_dung`, `parcels_json`...) - đây chính là hình dạng mà API sẽ gửi lên sau này, không phải hình dạng riêng của file Excel. Việc đọc Excel (`ExcelSourceAdapter`) chỉ có nhiệm vụ map cell -> `RawRecord`, không có logic nghiệp vụ nào khác.

**Lý do**: khi chuyển sang nhận dữ liệu qua API (đã được xác nhận là hướng đi kế tiếp), chỉ cần viết thêm 1 adapter mới (`ingestion/api_source.py`) cùng implement `SourceAdapter`, không phải sửa `models/`, `resolvers/`, `pipeline.py`.

**Hệ quả**: `ingestion/` là lớp DUY NHẤT được phép biết chi tiết về nguồn dữ liệu (số dòng Excel, request HTTP...). Nếu thấy logic nghiệp vụ rò rỉ vào adapter, đó là dấu hiệu thiết kế sai.

### ADR-003 - Resolver theo field, đăng ký tường minh

**Quyết định**: mỗi field/nhóm field trong `payload.json` có 1 class resolver riêng (`resolvers/<nhom>.py`), đăng ký thủ công trong `registry.py` (không auto-discovery qua reflection/decorator scan).

**Lý do**: nghiệp vụ nhặt dữ liệu khác nhau hoàn toàn theo từng field (được xác nhận rõ từ đầu bài toán) - dồn vào 1 hàm map lớn sẽ khó test và khó tinh chỉnh độc lập. Đăng ký tường minh giúp nhìn vào `registry.py`/`build_default_registry()` là biết ngay field nào đã có quy tắc, field nào chưa - phục vụ đúng workflow "cung cấp tiêu chí tới đâu, làm tới đó".

### ADR-004 - Truy vết nguồn gốc giá trị (`FieldResult`)

**Quyết định**: resolver không trả giá trị thô mà trả `FieldResult(value, confidence, source, note)`.

**Lý do**: dữ liệu OCR không đáng tin cậy đồng đều; cần biết 1 giá trị trong payload cuối lấy từ attempt nào/trường nguồn nào để phục vụ review thủ công và debug khi backend báo lỗi validate (như các lỗi `System.Guid`, field required quan sát được trong cột `error_message` của file mẫu).

**Việc còn mở**: toàn bộ field của `ThuaDats`, `Nhas`, `GiayChungNhans`, `ChuSuDungSoHuus` (chưa có shape rõ ràng) và phần lớn `DonDangKy` chưa có resolver.

---

## 2026-08-01 - Sửa thiết kế gộp dữ liệu trùng GCN

**Phản hồi nhận được**: dữ liệu GCN xuất hiện trùng trong Excel là do OCR nhiều lần (không phải lỗi nhập liệu); nếu gộp/loại bớt bản ghi ngay ở bước nạp dữ liệu, có nguy cơ mất dữ liệu ĐÚNG (ví dụ lần OCR đầu đọc được `ai_gcn_so_vao_so` nhưng lần sau lại không, hoặc ngược lại).

**Đã làm**:
- Bỏ `select_attempt`/`iter_selected_records` (logic "chọn 1 bản ghi đại diện" đã viết ở bản scaffold đầu) - đây chính là chỗ có nguy cơ mất dữ liệu mà phản hồi chỉ ra.
- `ResolverContext` đổi từ mang 1 `record: RawRecord` sang mang `attempts: list[RawRecord]` (toàn bộ các lần OCR/nộp đơn trùng `so_gcn`, giữ nguyên thứ tự nguồn).
- Thêm `resolvers/support.py::first_non_empty` - helper quét qua danh sách attempts theo thứ tự, lấy giá trị không rỗng đầu tiên, kèm chỉ số attempt để ghi vào `FieldResult.source`. Đây là 1 chiến lược phổ biến, không bắt buộc mọi resolver phải dùng.
- Cập nhật `XaIdResolver` dùng `first_non_empty` quét toàn bộ attempts thay vì chỉ đọc bản ghi đã chọn sẵn.
- Thêm test chứng minh hành vi cũ (chọn-rồi-gộp) sẽ làm mất dữ liệu còn hành vi mới thì không: `test_xa_id_falls_back_to_second_attempt_without_losing_first_attempt_data`, `test_duplicate_gcn_attempts_are_not_dropped_before_resolving`.

### ADR-002 - Giữ nguyên toàn bộ attempt trùng `so_gcn`, không gộp sớm

**Quyết định**: `grouping.group_by_so_gcn` chỉ nhóm các `RawRecord` theo `so_gcn`, không chọn/loại bỏ bản ghi nào. Việc quyết định "field X lấy giá trị từ attempt nào khi có nhiều attempt mâu thuẫn nhau" thuộc về từng resolver, không phải một quy tắc chung áp cho toàn bộ bản ghi.

**Lý do**: các lần OCR/nộp đơn khác nhau có thể đọc đúng-sai khác nhau ở từng trường riêng lẻ (không phải kiểu "lần sau luôn tốt hơn lần trước" hay ngược lại). Một quy tắc chọn-1-bản-ghi áp dụng chung sẽ luôn có trường hợp làm mất dữ liệu đúng từ bản ghi bị loại. Đây cùng logic với ADR-003 (nghiệp vụ nhặt dữ liệu là quyết định của từng field) - áp dụng cho cả việc chọn NGUỒN, không chỉ chọn CÁCH XỬ LÝ.

**Đánh đổi**: mỗi resolver cần tự xử lý việc có nhiều attempts thay vì nhận sẵn 1 bản ghi - phức tạp hơn 1 chút cho người viết resolver, đổi lại an toàn dữ liệu. `resolvers/support.py::first_non_empty` giảm bớt phần lặp lại của đánh đổi này.

**Việc còn mở**: `first_non_empty` mới bao phủ chiến lược đơn giản nhất ("giá trị không rỗng đầu tiên"). Các field cần chiến lược khác (ví dụ ưu tiên attempt có `ai_ocr_status == OK`, hợp nhất danh sách thay vì chọn 1 giá trị - như trường hợp `ai_bien_dong`/lịch sử biến động cần gộp theo mốc thời gian) sẽ cần logic riêng khi triển khai resolver tương ứng.

---

## 2026-08-01 - `ChuSuDungSoHuus`, trường hợp "Vợ chồng"

**Tiêu chí nhận được**: `ChuSuDungSoHuu` là kiểu discriminated union theo `LoaiDoiTuong`; với `LoaiDoiTuong = 3` ("Vợ chồng") có shape `DataVoChong.{NguoiThuNhat, NguoiThuHai}`. 3 quy tắc: (1) ưu tiên OCR, đặc biệt OCR biến động/chủ cuối hơn GCN gốc; (2) giấy tờ cá nhân ưu tiên CCCD mới hơn CMND cũ; (3) trùng họ tên giữa OCR và dữ liệu tự nhập thì lấy số giấy tờ theo CCCD mới. Đây là bộ quy tắc đầu tiên, còn tiếp tục bổ sung.

**Đã làm**:
- Cập nhật `models/payload.py`: thêm `NguoiSoHuu`, `VoChongData`, định hình lại `ChuSuDungSoHuu` theo shape mẫu được cung cấp.
- Viết `resolvers/chu_su_dung.py::VoChongResolver` - phân tích toàn bộ 43 bản ghi trong `00004.xlsx` để tìm các biến thể thực tế của trường hợp "Vợ chồng" trước khi code (không chỉ dựa vào 1 ví dụ mẫu), phát hiện: (a) OCR đôi khi gộp 2 tên vào 1 item bằng chữ "và" thay vì 2 item riêng; (b) có GCN với 4 người cùng gắn nhãn "Vợ chồng" (nhiều khả năng 2 thế hệ); (c) có GCN `ai_chu_cuoi` rỗng, phải fallback về `ai_chu_su_dung`.
- Thêm `resolvers/support.py::parse_vn_date`, `to_int` (chuyển đổi cơ học, dùng chung).

### ADR-005 - Dùng nhãn `"Loại đối tượng"` để XÁC NHẬN loại quan hệ, không suy đoán từ số lượng người

**Quyết định**: resolver chỉ coi 1 GCN là trường hợp "Vợ chồng" khi `ai_chu_su_dung` có ít nhất 1 người được OCR gắn nhãn `"Loại đối tượng": "Vợ chồng"`. Sau khi xác nhận, mới ưu tiên lấy CHI TIẾT (tên, giấy tờ...) từ `ai_chu_cuoi` nếu đúng có 2 người ở đó (theo quy tắc 1).

**Lý do**: thiết kế ban đầu (trong lúc viết) từng định dùng luôn "nếu `ai_chu_cuoi` có đúng 2 người thì coi là vợ chồng" - nhưng điều đó SAI: 2 đồng sở hữu không phải vợ chồng (anh em ruột, đồng thừa kế...) cũng hoàn toàn có thể xuất hiện thành 2 người trong `ai_chu_cuoi`. Chỉ có nhãn `"Loại đối tượng"` trong `ai_chu_su_dung` mới thực sự nói lên bản chất quan hệ. Tách "xác nhận loại quan hệ" và "chọn nguồn lấy chi tiết" thành 2 bước riêng giúp tránh nhầm lẫn này.

**Việc còn mở / cần xác nhận thêm**:
- Trường hợp có nhiều hơn 2 người cùng gắn "Vợ chồng" MÀ `ai_chu_cuoi` cũng không có đúng 2 người để đối chiếu (không gặp trong `00004.xlsx`, nhưng có thể xảy ra) → hiện resolver trả về `missing`, chưa có quy tắc tách cặp.
- `DaChet` hiện mặc định `False` (không có nguồn dữ liệu) - cần xác nhận có đúng không.
- `NgayCapGiayToISO8601` hiện lấy từ `"Ngày cấp định danh"` trong OCR - giả định đây là ngày cấp giấy tờ tùy thân, cần xác nhận (thuật ngữ "định danh" có thể ám chỉ định danh điện tử, khác khái niệm).
- Khớp tên giữa OCR và `chu_su_dung` (quy tắc 3) dùng so khớp chuỗi chính xác (chuẩn hóa hoa/thường + khoảng trắng), KHÔNG fuzzy-match - một số trường hợp OCR sai chính tả nhẹ (vd "PHAN XUÂN DƯƠNG" vs "Phan Xuân Dượng" trong `00004.xlsx`, `so_gcn=010105264600108`) sẽ không khớp được và resolver âm thầm fallback về giấy tờ của chính OCR thay vì báo lỗi - chấp nhận được ở mức độ hiện tại nhưng nên biết trước.
- Chưa xử lý `LoaiDoiTuong` nào khác ngoài "Vợ chồng" (Cá nhân, Thừa kế...) - những GCN không có nhãn "Vợ chồng" sẽ luôn trả về `ChuSuDungSoHuus: missing` (giữ nguyên `[]`) ở bước này.

---

## 2026-08-01 - `ChuSuDungSoHuus`, thêm LoaiDoiTuong=1 ("Cá nhân")

**Tiêu chí nhận được**: shape `DataCaNhan.{HoTen, LoaiGiayTo, SoGiayTo, DiaChi, DaChet, Id}` (nhỏ hơn `NguoiSoHuu` - không có `NamSinh`, `GioiTinh`, `NgayCapGiayToISO8601`, `NoiCapGiayTo`). Quy tắc: vẫn ưu tiên OCR/biến động/chủ cuối; trùng họ tên giữa OCR và dữ liệu tự nhập thì ưu tiên CCCD mới (giống quy tắc 3 của "Vợ chồng"). Người dùng chủ động nói sẽ đi hết khung các nhóm trường trước, đi sâu chi tiết từng field sau - nên từ đây ưu tiên phủ rộng hơn là làm sâu.

**Đã làm**:
- Thêm `DataCaNhanInfo` vào `models/payload.py`, `ChuSuDungSoHuu.DataCaNhan`.
- Thêm `resolvers/chu_su_dung.py::CaNhanResolver`.
- **Đổi kiến trúc đăng ký**: `ResolverRegistry` chỉ cho 1 resolver / field_path, nhưng giờ `ChuSuDungSoHuus` cần nhiều "loại đối tượng" cùng ghi vào 1 field. Giải pháp: thêm `ChuSuDungSoHuusResolver` làm **dispatcher** (thử `VoChongResolver` rồi `CaNhanResolver` theo thứ tự, trả kết quả đầu tiên không missing) - đây là resolver DUY NHẤT được đăng ký vào registry cho field này; `VoChongResolver`/`CaNhanResolver` vẫn là class độc lập, test được riêng, chỉ không đăng ký trực tiếp nữa.
- Tách logic "áp quy tắc 3 (ưu tiên CCCD khi trùng tên)" thành hàm dùng chung `_resolve_so_giay_to`, vì giờ cả `VoChongResolver` và `CaNhanResolver` đều cần.

**Phát hiện quan trọng khi chạy golden test**: `expected_payload.json` mẫu (GCN `10101070103`) có `ChuSuDungSoHuus: []`, nhưng sau khi có `CaNhanResolver`, GCN này resolve ra 1 người (`ai_chu_cuoi` có đúng 1 người: "Nguyễn Duy Bình"). Đây **không phải lỗi** - `payload.json` mẫu được soạn ở thời điểm còn chưa có bất kỳ rule nào cho `ChuSuDungSoHuus`, nên `[]` chỉ là placeholder, không phải khẳng định nghiệp vụ "GCN này không có chủ sở hữu". Đã bỏ assertion so khớp cứng field này trong golden test (xem `tests/test_pipeline_golden.py`), thay bằng test riêng dùng chính GCN thật (`CG 748902`) khớp đúng ví dụ người dùng cung cấp.

**Lưu ý nghiệp vụ đáng cân nhắc (chưa hỏi lại, chỉ ghi nhận)**: với GCN `10101070103`, `chu_su_dung` (thu thập tại chỗ, người đang đứng ra đăng ký hôm nay) là "Nguyễn Đức Minh", nhưng `ai_chu_cuoi` (OCR, phản ánh trạng thái trên giấy tại thời điểm biến động gần nhất được ghi nhận - năm 2000) là "Nguyễn Duy Bình" - 2 người khác nhau. Resolver đang tuân thủ đúng quy tắc 1 (ưu tiên chủ cuối OCR) nên chọn "Nguyễn Duy Bình". Nếu nghiệp vụ thực tế muốn ưu tiên người đang đăng ký hôm nay trong tình huống này, cần 1 quy tắc bổ sung để phân biệt "chủ cuối theo giấy tờ cũ" và "người nộp hồ sơ hiện tại".

**Coverage sau thay đổi**: 35/43 GCN trong `00004.xlsx` resolve được `ChuSuDungSoHuus` (trước đó: 0). 8 GCN còn lại chủ yếu là trường hợp nhiều đồng sở hữu không phải vợ chồng (chưa có quy tắc, cố tình không đoán - xem ADR-005).

---

## 2026-08-01 - `ThuaDats`

**Bối cảnh**: người dùng xác nhận đã hiểu vấn đề "chủ cuối OCR có thể là người đã mất, con cái mới là người đi kê khai" từ phần `ChuSuDungSoHuus` trước, sẽ xác nhận lại quy tắc sau - và chủ động chuyển hướng sang đi hết khung các nhóm trường trước ("đi hết khung các trường thông tin trước rồi đi vào chi tiết sau"), thay vì đào sâu `ChuSuDungSoHuus` ngay.

**Tiêu chí nhận được**: `DiaChi`, `SoHieuToBanDo` (số tờ), `SoThuTuThua` (số thửa) ưu tiên dữ liệu người dùng nhập (`parcels_json`). `DienTich` và "các thông tin khác" lấy từ OCR (`ai_thua_dat`).

**Đã làm**:
- Viết `resolvers/thua_dat.py::ThuaDatsResolver` - dùng lại đúng pattern "whole-list resolver" của `ChuSuDungSoHuus` (field_path không có `.`/`[]`, resolver tự dựng nguyên danh sách `list[ThuaDat]`). Điều này xác nhận pattern này generalize tốt cho field kiểu mảng trực tiếp của `Payload`, không chỉ riêng cho `ChuSuDungSoHuus` - xem cập nhật ở `pipeline.md`.
- `parcels_json` quyết định **có bao nhiêu** thửa đất và danh tính từng thửa (`Id` lấy thẳng từ `ma_thua_dat`, không sinh mới - khác với các Id khác trong dự án). Nếu không có `parcels_json`, trả về `missing` (không suy đoán số lượng thửa từ OCR).
- Phát hiện khi khảo sát dữ liệu: 2 GCN (`010105578604196`, `BG 064902`) có 2 phần tử `parcels_json` nhưng **trùng `ma_thua_dat`** - chỉ là 2 lần ghi nhận GPS/ảnh khác nhau cho CÙNG 1 thửa, không phải 2 thửa khác nhau → thêm bước loại trùng theo `ma_thua_dat` trước khi dựng `ThuaDat`.
- `ai_thua_dat` khớp theo **vị trí (index)** với danh sách thửa đã loại trùng - chưa có dữ liệu thật nào trong `00004.xlsx` có nhiều hơn 1 thửa phân biệt để kiểm chứng cách khớp nào đáng tin hơn.
- `DaMucDichs` (lồng trong `ThuaDat`) cũng được điền ở đây (coi là 1 phần của "thông tin khác... lấy ở OCR"), nhưng chỉ các field ánh xạ cơ học/trực tiếp được (xem docstring đầu file để biết chi tiết + giả định cho từng field).
- Thêm `resolvers/support.py::to_float`.

**Xác minh bằng ground-truth thật**: khác với `ChuSuDungSoHuus` (payload mẫu ban đầu chỉ là placeholder rỗng), `ThuaDats` trong `payload.json` mẫu ban đầu LÀ dữ liệu đích thật đã map tay. Golden test so sánh đầy đủ (trừ `Id` của `DaMucDich`, vốn sinh ngẫu nhiên) - **khớp hoàn toàn** với `expected_payload.json`, kể cả các field phụ như `ThoiHanSuDungLauDai=false`, `SuDungChung=false`. Đây là xác nhận mạnh cho cả logic lẫn các giả định đã đưa ra.

**Việc còn mở**:
- `LoaiMucDichSuDungDatId` cần bảng tra cứu mã nghiệp vụ (chưa có) - để `None`.
- `DienTichPhapLy`, `DatTranhChap`, `GhiChu` của `DaMucDich` không có nguồn dữ liệu trong `00004.xlsx` - để `None`/`False` mặc định.
- Cách khớp `ai_thua_dat` với thửa đất khi có NHIỀU hơn 1 thửa phân biệt trong cùng GCN mới chỉ khớp theo vị trí (index), chưa có dữ liệu thật để kiểm chứng.

**Coverage**: 41/43 GCN trong `00004.xlsx` resolve được `ThuaDats` (2 GCN không có `parcels_json` nào cả).

---

## 2026-08-01 - `Nhas`

**Tiêu chí nhận được**: "cứ lấy ở dữ liệu OCR ra thôi" - khác `ThuaDats`, không có nguồn "người dùng nhập" riêng cho nhà/tài sản gắn liền với đất.

**Đã làm**:
- Viết `resolvers/nha.py::NhasResolver` - whole-list resolver thứ 3, đơn giản hơn `ThuaDatsResolver` vì chỉ có 1 nguồn (`ai_tai_san`), không cần bước loại trùng hay khớp giữa 2 nguồn.
- Đối chiếu từng field với `ai_tai_san` trong `00004.xlsx`: chỉ `SoTang`, `DienTichSan`, `DienTichXayDung` có nguồn trực tiếp. `SoNha`, `DienTichSuDung`, `DienTichSoHuuChung`, `DienTichSoHuuRieng`, `NamXayDung`, `NamHoanThanh` không có field OCR tương ứng nào trong dữ liệu mẫu - để `None`. `LoaiTaiSanNhaId`, `LoaiCapNhaId` cần bảng tra cứu mã nghiệp vụ (như `LoaiMucDichSuDungDatId` của `ThuaDats`) - chưa có, để `None`.
- Golden test so với `payload.json` gốc (ground-truth thật, GCN `10101070103`) khớp 100% (trừ `Id` ngẫu nhiên) - xác nhận đúng tất cả các field để `None` thực sự là `null` trong ví dụ đích, không phải thiếu sót.

**Việc còn mở**: chưa gặp GCN nào trong `00004.xlsx` có nhiều hơn 1 item `ai_tai_san` (nhiều nhà/tài sản trên 1 GCN) nên chưa kiểm chứng được liệu có cần đối chiếu `Nha` với `ThuaDat` tương ứng hay không khi có nhiều thửa.

**Coverage**: 41/43 GCN (2 GCN không có OCR nào cả, trùng với 2 GCN thiếu `ThuaDats`).

---

## 2026-08-01 - `GiayChungNhans`

**Tiêu chí nhận được**: quy tắc phân loại "Loại GCN" dựa trên định dạng `SoHieuGiayChungNhan` (OCR "Số phát hành") và ngày cấp (OCR "Ngày cấp") - 6 loại: Luật Đất Đai 1993 (1 chữ + 6 số), Luật Đất Đai 2003 (bắt đầu 'A', 2 chữ + 6 số), NĐ 88 (2 chữ khác 2003, cấp trước 01/07/2014), NĐ 43 (cùng định dạng NĐ 88, cấp sau 01/07/2014), NĐ 60 (11 số, cấp trước 06/09/2006), NĐ 90 (15 số, cấp sau 06/09/2006).

**Đã làm**:
- Viết `resolvers/giay_chung_nhan.py::GiayChungNhansResolver` - whole-list resolver thứ 4, luôn tạo đúng 1 phần tử (không như `ThuaDats`/`Nhas` có thể nhiều).
- Hàm phân loại `_classify_loai_gcn` áp đúng 6 quy tắc bằng regex + so sánh ngày, bỏ qua khoảng trắng giữa phần chữ và phần số (dữ liệu thật có dạng `"AE 993401"`).
- Bảng tra cứu `_LOAI_GCN_INFO`: **chỉ Nghị định 90 có `LoaiGiayChungNhanId`/`MaLoaiGiayChungNhan` được xác nhận** (từ `payload.json` mẫu gốc). 5 loại còn lại chỉ điền `TenLoaiGiayChungNhan` (theo đúng văn bản mô tả người dùng cung cấp), để `LoaiGiayChungNhanId`/`MaLoaiGiayChungNhan` là `None` - không đoán mã nghiệp vụ, cùng nguyên tắc với `LoaiMucDichSuDungDatId`/`LoaiTaiSanNhaId`.

**MÂU THUẪN QUAN TRỌNG phát hiện khi chạy golden test - CẦN NGƯỜI DÙNG XÁC NHẬN LẠI**: GCN `10101070103` (ví dụ gốc trong `payload.json` mẫu ban đầu) có `SoHieuGiayChungNhan = "10101070103"` (11 số) và `NgayVaoSoISO8601 = "2000-08-15"` (trước 06/09/2006) - theo ĐÚNG quy tắc vừa cung cấp, đây phải là **Nghị định 60**. Nhưng `payload.json` mẫu lại ghi là **Nghị định 90** (`LoaiGiayChungNhanId=4`). Resolver ưu tiên tuân theo quy tắc mới (rõ ràng, có chủ đích) hơn ví dụ cũ (nhiều khả năng là bản nháp trước khi có quy tắc chính thức - đã từng gặp tình huống tương tự với `ChuSuDungSoHuus`). Đã viết test khẳng định rõ 2 kết quả khác nhau này (`test_don_dang_ky_fields_match_expected_payload`), không âm thầm chọn 1 bên.

**Phát hiện thêm (cùng GCN)**: `SoVaoSo` nguồn thực (`ai_gcn_so_vao_so = "13079 2000"`) khác `null` trong `payload.json` mẫu - cùng dạng "ví dụ cũ có thể chưa đầy đủ" như trên, không tự ý ép về `null` để khớp mẫu.

**Giới hạn kiến trúc đã ghi nhận (chưa làm)**: `PhapNhanId`, `ThuaDatIds`, `DaMucDichIds`, `NhaIds` cần tham chiếu sang các object ĐÃ RESOLVE ở nơi khác trong cùng payload (vd cần biết `ThuaDat.Id` đã resolve ra gì) - nhưng `ResolverContext` hiện chỉ mang dữ liệu nguồn (`attempts`), không mang payload đang được dựng. Đây là giới hạn kiến trúc thật, cần thiết kế thêm (`ResolverContext` mang thêm payload đang xây, hoặc 1 bước "liên kết" chạy sau khi mọi whole-list resolver đã xong) khi có yêu cầu cho các field này.

**Coverage trên `00004.xlsx`** (43 GCN): 6 GCN không có `ai_gcn_so_phat_hanh` (không tạo được `GiayChungNhan`); trong 37 GCN còn lại - 19 NĐ 60, 7 NĐ 90, 5 NĐ 88, 1 Luật 2003, 0 Luật 1993, 0 NĐ 43, 6 không khớp mẫu nào (số hiệu có độ dài khác 11/15 hoặc không có ngày cấp để phân biệt - đúng hành vi mong đợi, không đoán).

---

## 2026-08-02 - UI xem & test (Streamlit)

**Yêu cầu**: 1 frontend nhỏ để trực quan hóa và test dữ liệu - chọn nguồn dữ liệu, tạo `DonDangKy` (đơn/payload) tự động cho toàn bộ dữ liệu HOẶC chọn 1 dòng để tạo riêng, xem kết quả đơn được tạo ra. Đã hỏi và chọn **Streamlit** thay vì FastAPI+HTML (lý do: đây là công cụ test/QA nội bộ, không nhằm thành production API - Streamlit gọi thẳng pipeline hiện có, không cần lớp API riêng).

**Đã làm**:
- `app/streamlit_app.py` - không nằm trong package `land_normalizer` (đây là công cụ đứng ngoài nhìn vào, không phải logic nghiệp vụ) - tự thêm `src/` vào `sys.path` để import trực tiếp.
- Sidebar: chọn file `.xlsx` có sẵn trong `data/raw/` hoặc tải file mới (lưu luôn vào `data/raw/` để lần sau dùng lại). 2 nút hành động: "Tạo đơn cho TOÀN BỘ dữ liệu" (chạy `pipeline.build_payload` cho mọi `so_gcn`) và "Tạo đơn cho dòng này" (chỉ 1 `so_gcn` được chọn) - cả 2 đều gọi thẳng `grouping.group_by_so_gcn` + `pipeline.build_payload`, giống hệt cách `cli.py` làm, không qua lớp trung gian nào khác.
- Tab "Tổng quan": bảng coverage (đã resolve bao nhiêu / tổng field, field nào còn thiếu) cho mọi GCN đã tạo đơn.
- Tab "Chi tiết 1 GCN": xem dữ liệu nguồn thô (từng `attempt`), payload JSON đầy đủ (tải về được), và **log resolve từng field** - hiển thị trực tiếp `FieldResult.confidence`/`source`/`note` đã có sẵn trong pipeline từ đầu dự án (thiết kế truy vết nguồn gốc - ADR-004 - giờ mới thực sự "dùng được bằng mắt thường" qua UI này).
- Test bằng `streamlit.testing.v1.AppTest` (chạy thực sự script + click nút, không chỉ `curl` shell tĩnh) để xác nhận không có exception khi bấm cả 2 nút hành động trên dữ liệu thật (`00004.xlsx`, 43 GCN) - không viết thành pytest chính thức (UI đổi nhanh, dùng AppTest thủ công khi cần là đủ ở giai đoạn này).
- Thêm dependency group `ui` (`streamlit`, `pandas`) trong `pyproject.toml`.

**Việc còn mở**: chưa xử lý trường hợp `so_gcn` trùng tên file khi tải lên (ghi đè trực tiếp); chưa có cách xóa file khỏi `data/raw/` từ UI.

---

## 2026-08-03 - Sửa lỗi: crash toàn bộ file khi 1 dòng có dữ liệu OCR "bẩn"

**Lỗi gặp phải**: người dùng thử UI với dữ liệu ngoài `00004.xlsx` (đúng mục đích UI được tạo ra - test với dữ liệu thật đa dạng hơn), gặp `ValidationError` khi nạp file: `ai_thua_dat.0.Mục đích sử dụng.0.Sử dụng chung` - OCR trả về `""` (chuỗi rỗng) thay vì `true`/`false`, trong khi `AiMucDichSuDungItem.su_dung_chung` khai báo kiểu `bool | None` (strict) - vi phạm chính nguyên tắc đã ghi trong docstring `raw_record.py` ("OCR tra ve du lieu khong dong nhat... khong duoc dat kieu strict"). Hậu quả nghiêm trọng hơn bản thân lỗi: `RawRecord.model_validate` raise exception làm **crash toàn bộ `iter_records()`**, tức 1 dòng lỗi khiến mất luôn kết quả của TẤT CẢ các dòng khác trong file - vi phạm nguyên tắc "1 dòng lỗi không chặn dòng khác" đã ghi trong `docs/modules/ingestion.md` nhưng chưa thực sự được áp dụng cho lỗi validate (chỉ mới áp dụng cho lỗi parse JSON).

**Đã làm** (2 lớp sửa, không chỉ vá đúng field bị báo lỗi):
1. **Sửa field cụ thể**: `su_dung_chung` đổi kiểu sang `bool | str | int | float | None` (thêm alias kiểu `_LOOSE_BOOL` trong `raw_record.py`). Thêm `resolvers/support.py::to_bool` - ép kiểu OCR về bool đúng cách (chấp nhận `true`/`false`/`1`/`0` dạng chuỗi, `None` khi không nhận dạng được - **cố tình không dùng `bool()` của Python trực tiếp vì `bool("false")` là `True`** do chuỗi không rỗng luôn truthy - đây là bug tiềm ẩn khác suýt bị đưa vào nếu chỉ sửa qua loa). `resolvers/thua_dat.py` đổi sang dùng `to_bool`.
2. **Sửa nguyên nhân gốc ở tầng ingestion**: `ExcelSourceAdapter.iter_records` bắt `pydantic.ValidationError` cho từng dòng, log warning kèm `so_gcn` và bỏ qua dòng đó, KHÔNG để crash cả vòng lặp - áp dụng đúng nguyên tắc đã ghi nhưng chưa làm. Việc này quan trọng hơn fix (1) vì bảo vệ được trước các field "bẩn" TƯƠNG TỰ nhưng CHƯA từng gặp (không phải chỉ riêng `su_dung_chung`).

**Test hồi quy**:
- `test_thua_dat.py`: `su_dung_chung=""` -> `SuDungChung=False`; `su_dung_chung="false"` (chuỗi) -> `SuDungChung=False` (không phải `True` như bug `bool()` sẽ gây ra).
- `test_support.py::test_to_bool` - parametrize toàn bộ input dạng OCR thường gặp.
- `test_excel_source.py::test_skips_row_that_fails_raw_record_validation_without_crashing_rest` - dựng file Excel giả trong test (1 dòng hợp lệ + 1 dòng vi phạm `RawRecord`), xác nhận chỉ dòng lỗi bị bỏ qua, dòng còn lại vẫn nạp được.

**Việc còn mở**: `ChuSuDungThucDia.dai_dien_thua_ke` vẫn khai báo `bool | None` strict (dữ liệu thu thập tại chỗ qua app có cấu trúc, rủi ro thấp hơn OCR, chưa có bằng chứng lỗi thật) - chưa sửa phòng ngừa, chỉ sửa khi có bằng chứng cụ thể (tránh sửa "phòng thủ" tràn lan không có cơ sở).

---

## 2026-08-03 - Đổi nguồn `SoHieuGiayChungNhan`: `ai_gcn_so_phat_hanh` (OCR) → `so_gcn`

**Phát hiện**: người dùng test với file dữ liệu thật khác (2231 dòng, không phải `00004.xlsx`) báo GCN `010117624804106` "không xác định được" `GiayChungNhans` dù dữ liệu nguồn rõ ràng có đủ thông tin. Điều tra: `GiayChungNhansResolver` khi đó chỉ đọc `ai_gcn_so_phat_hanh` (OCR) làm `SoHieuGiayChungNhan` - dòng này field đó rỗng (`None`), trong khi `so_gcn` = `"010117624804106"` sẵn có.

Khảo sát toàn bộ 2231 dòng của file đó phát hiện vấn đề lớn hơn nhiều triệu chứng ban đầu: `ai_gcn_so_phat_hanh` rỗng hoàn toàn ở ~14% dòng; trong số còn lại, **~37% (706/1922 dòng) khác với `so_gcn`** - kiểu lỗi OCR quan sát được: thiếu/thừa tiền tố chữ cái (`AB 759930` OCR đọc thành `759930`), nhiễu tiền tố lạ (`SSAG 954931` thay vì `AG 954931`), hoặc đọc nhầm sang văn bản/nhãn khác hoàn toàn (`8361 2002 QSDĐ`). `so_gcn` (không phải OCR, nguồn gốc chưa xác nhận rõ nhưng ổn định hơn hẳn) trông đáng tin hơn nhiều so với giả định ban đầu.

**Quyết định của người dùng**: đổi hẳn sang ưu tiên `so_gcn` làm nguồn `SoHieuGiayChungNhan`, chỉ fallback về `ai_gcn_so_phat_hanh` (OCR) khi `so_gcn` rỗng (trên thực tế gần như không xảy ra vì `RawRecord.so_gcn` là field bắt buộc và `ExcelSourceAdapter` đã lọc bỏ dòng không có `so_gcn` từ bước đọc file).

**Đã làm**:
- Sửa `GiayChungNhansResolver`: nguồn chính = `ctx.so_gcn`, fallback OCR chỉ khi rỗng.
- Khi `so_gcn` và OCR cùng có nhưng khác nhau: vẫn dùng `so_gcn`, nhưng ghi giá trị OCR khác biệt vào `FieldResult.note` (không âm thầm bỏ qua chênh lệch - hữu ích khi review qua UI, xem `app/streamlit_app.py` cột "Ghi chú").
- Cập nhật toàn bộ test theo nguồn mới; thêm test hồi quy đúng kịch bản đã gặp (OCR rỗng vẫn resolve được) và test cho note cảnh báo chênh lệch.
- **Không** đưa file dữ liệu thật (2231 dòng, chứa thông tin cá nhân thật) vào fixture/test đã commit - chỉ dùng ví dụ tổng hợp mô phỏng đúng mẫu lỗi quan sát được, vì lý do bảo mật dữ liệu cá nhân.

**Lưu ý cho các resolver sau này dùng `ai_gcn_*`**: phát hiện này cho thấy không nên mặc định "OCR luôn đáng tin hơn dữ liệu khác" một cách tuyệt đối - cần đối chiếu thực tế trước khi quyết định nguồn ưu tiên, kể cả khi quy tắc ban đầu nói "ưu tiên OCR" (như đã áp dụng đúng cho `ChuSuDungSoHuus`, nơi OCR biến động/chủ cuối THỰC SỰ đáng tin hơn GCN gốc - không phải quy luật chung cho mọi field).
