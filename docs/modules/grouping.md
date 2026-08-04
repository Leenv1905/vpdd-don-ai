# Module `grouping`

Vị trí: `src/land_normalizer/grouping/attempt_selector.py`

## Mục đích

Gom các `RawRecord` cùng `so_gcn` lại thành 1 danh sách (`attempts`) - **không chọn, không loại bỏ, không gộp** bất kỳ bản ghi nào.

```python
def group_by_so_gcn(records: Iterable[RawRecord]) -> dict[str, list[RawRecord]]: ...
```

## Vì sao không gộp ở đây (ADR-002)

Một GCN có thể được OCR/nộp đơn nhiều lần với chất lượng dữ liệu khác nhau ở **từng trường riêng lẻ** - không phải kiểu "lần sau luôn đầy đủ hơn lần trước". Ví dụ thực tế từ `00004.xlsx` (`so_gcn = "10101070103"`, dòng 4 và 5):

- Dòng 4 có `ai_gcn_so_vao_so = "13079 2000"`, dòng 5 thì không.
- Dòng 5 có mô tả biến động (`ai_bien_dong`) chi tiết hơn dòng 4.

Nếu bước gom này chọn sẵn "1 bản ghi đại diện" (bản đầu tiên viết ra là bản scaffold ban đầu, xem [lich-su-phat-trien.md](../lich-su-phat-trien.md) mục "Sửa thiết kế gộp dữ liệu trùng GCN"), bất kỳ lựa chọn nào cũng sẽ làm mất dữ liệu đúng ở phía bị loại đối với ít nhất một trường. Vì vậy pipeline giữ nguyên toàn bộ `attempts` và đưa xuống tận resolver - nơi biết rõ nghiệp vụ của riêng field đó nên quyết định lấy/gộp dữ liệu thế nào (xem [resolvers.md](resolvers.md) và `resolvers/support.py`).

## Mở rộng

Module này cố tình **rất mỏng**. Không thêm logic "chọn bản ghi tốt nhất" vào đây dù có vẻ tiện - logic đó thuộc về từng resolver. Nếu nhiều resolver cùng cần 1 chiến lược gộp giống nhau, tách chiến lược đó thành helper trong `resolvers/support.py` (như `first_non_empty`) chứ không đưa lên tầng gom này.
