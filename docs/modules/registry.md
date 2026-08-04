# Module `registry`

Vị trí: `src/land_normalizer/registry.py`

## Mục đích

Nơi tập hợp **tường minh** tất cả resolver đang hoạt động, ánh xạ `field_path -> Resolver`.

```python
class ResolverRegistry:
    def register(self, resolver: Resolver) -> None: ...   # raise neu field_path da dang ky
    def get(self, field_path: str) -> Resolver | None: ...
    def field_paths(self) -> list[str]: ...


def build_default_registry() -> ResolverRegistry:
    from land_normalizer.resolvers import chu_su_dung, don_dang_ky
    registry = ResolverRegistry()
    for resolver in [*don_dang_ky.RESOLVERS, *chu_su_dung.RESOLVERS]:
        registry.register(resolver)
    return registry
```

## Vì sao đăng ký thủ công, không auto-discovery

Có thể dùng decorator + `pkgutil` để tự động quét mọi resolver trong `resolvers/`, nhưng dự án cố tình **không làm vậy**: đọc thẳng `build_default_registry()` phải cho biết ngay lập tức module resolver nào đang được dùng, không cần chạy code hay đoán quy ước đặt tên. Việc này quan trọng vì nghiệp vụ được cung cấp dần theo field (không phải toàn bộ 1 lần) - registry chính là "danh sách việc đã xong" tường minh nhất trong dự án.

`ResolverRegistry.register` chủ động raise nếu 1 `field_path` bị đăng ký 2 lần - tránh tình huống 1 field vô tình có 2 resolver, resolver sau âm thầm đè resolver trước.

**Field có nhiều "loại" cùng ghi vào 1 danh sách** (vd `ChuSuDungSoHuus` - discriminated union theo `LoaiDoiTuong`, mỗi loại 1 resolver riêng): KHÔNG đăng ký từng resolver con trực tiếp (sẽ vi phạm ràng buộc 1 field_path/1 resolver ở trên). Thay vào đó viết 1 resolver **dispatcher** thử từng loại theo thứ tự và chỉ đăng ký dispatcher đó - xem `resolvers/chu_su_dung.py::ChuSuDungSoHuusResolver` và [resolvers.md](resolvers.md).

## Mở rộng

Khi thêm resolver cho nhóm mới (vd `ThuaDats`), thêm vào `build_default_registry()`:

```python
def build_default_registry() -> ResolverRegistry:
    from land_normalizer.resolvers import don_dang_ky, thua_dat

    registry = ResolverRegistry()
    for resolver in [*don_dang_ky.RESOLVERS, *thua_dat.RESOLVERS]:
        registry.register(resolver)
    return registry
```
