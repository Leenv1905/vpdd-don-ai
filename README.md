# land-normalizer

Chuan hoa du lieu dat dai thu thap tai cho + OCR tu Giay chung nhan QSDD ve
`payload.json` chuan (schema dinh nghia trong `src/land_normalizer/models/payload.py`).

> Tai lieu ky thuat day du (phan tich kien truc, cac quyet dinh thiet ke, lich su
> phat trien, chi tiet tung module): xem thu muc [`docs/`](docs/README.md).

## Kien truc

```
RawRecord (input contract)          <-- day la bien gioi on dinh
   ^                 ^
   |                 |
ExcelSourceAdapter   ApiSourceAdapter (se them sau, giai doan production)
(giai doan dev)

RawRecord --(grouping: gop nhieu lan OCR/nop don cung 1 GCN)--> 1 RawRecord
        --(registry: chay tung Resolver cho tung field)--> Payload
```

- **`models/raw_record.py`** - hinh dang du lieu dau vao (giong het cac key
  `ai_*`, `chu_su_dung`, `parcels_json`... trong file Excel mau). Day cung se la
  request body cua API sau nay - **khong sua file nay khi doi nguon du lieu**.
- **`models/payload.py`** - hinh dang du lieu dau ra, khop 1:1 `payload.json` mau.
- **`ingestion/`** - noi duy nhat "biet" du lieu den tu dau. Hien co
  `ExcelSourceAdapter`. Khi co API that, them `ingestion/api_source.py` implement
  cung `SourceAdapter` protocol (`iter_records() -> Iterator[RawRecord]`), roi tro
  entrypoint (vd FastAPI route) goi `pipeline.run_from_records(...)` y het CLI dang
  goi. Khong sua `resolvers/`, `pipeline.py`, `registry.py`.
- **`grouping/attempt_selector.py`** - gop cac lan nop/OCR trung `so_gcn` thanh 1
  danh sach `attempts` (KHONG chon/loai bo ban ghi nao - xem docs/lich-su-phat-trien.md
  ADR-002). Tung resolver tu quyet dinh lay/gop du lieu tu attempt nao.
- **`resolvers/`** - moi field (hoac nhom field) trong payload dich co 1 resolver
  rieng, dang ky trong `registry.py`. Day la noi ban se lam viec nhieu nhat khi
  cung cap tieu chi nghiep vu tung field.
- **`pipeline.py`** - ghep tat ca lai: RawRecord -> chay moi resolver da dang ky ->
  Payload + bao cao field nao da resolve / field nao con thieu.

## Cai dat

```
python -m pip install -e ".[dev]"
```

## Chay dev tren file Excel mau

```
python -m land_normalizer run --input data/raw/00004.xlsx --out data/out
```

In ra danh sach field da resolve/con thieu cho tung GCN, ghi 1 file
`data/out/<so_gcn>.json` cho moi ban ghi.

## Chay UI (xem & test truc quan)

```
python -m pip install -e ".[ui]"
streamlit run app/streamlit_app.py
```

Cong cu dev/QA bang Streamlit - chon file Excel nguon (co san trong `data/raw/`
hoac tai len file khac), tao don cho TOAN BO du lieu hoac chi 1 dong (`so_gcn`)
duoc chon, xem payload JSON sinh ra kem log resolve tung field (gia tri, do tin
cay, nguon, ghi chu - lay thang tu `FieldResult`). Khong phai san pham cuoi, chi
phuc vu xem/test trong luc phat trien - xem `app/streamlit_app.py`.

## Chay test

```
python -m pytest
```

`tests/test_pipeline_golden.py` chay full pipeline tren `data/raw/00004.xlsx` va so
sanh voi `tests/fixtures/00004/expected_payload.json` (chinh la `payload.json` mau
ban cung cap) - **nhung chi so sanh cac field da co resolver**. Khi them resolver
moi cho field nao, them assertion cho field do vao test nay.

## Quy trinh them 1 field moi (workflow chinh khi lam viec voi ban)

1. Xac dinh field dich trong `payload.json` (vd `ThuaDats[].DienTichPhapLy`).
2. Ban cung cap quy tac nghiep vu: lay tu nguon nao, uu tien nguon nao khi co
   nhieu nguon, xu ly truong hop thieu/mau thuan du lieu ra sao.
3. Viet 1 `Resolver` moi trong `resolvers/<nhom>.py`, tra ve `FieldResult(value,
   confidence, source, note)` de truy vet duoc gia tri lay tu dau.
4. Dang ky resolver trong `registry.py`.
5. Viet unit test rieng cho resolver (nhu `tests/test_resolvers/test_don_dang_ky.py`)
   + cap nhat golden test them assertion cho field do.
6. Chay `python -m land_normalizer run ...` tren du lieu that de xem coverage tang.

Cac field co logic phuc tap (tra bang tra cuu ma nghiep vu, fuzzy-match text OCR,
suy luan tu lich su bien dong...) se can them lookup data trong `lookups/` - thu
muc nay da tao san, chua co du lieu (se dien khi ban cung cap danh muc chuan, vd
bang Loai muc dich su dung dat, Loai giay chung nhan...).

## Ke hoach cho API (giai doan sau)

Khi co API that nhan du lieu thu thap + OCR:

1. Dinh nghia lai (neu can) `RawRecord` cho khop dung payload API se gui - hien no
   da duoc thiet ke bam sat cau truc `ai_*`/`chu_su_dung`/`parcels_json` nen kha
   nang phai sua la it.
2. Them `ingestion/api_source.py` (co the la 1 FastAPI router) nhan JSON body,
   validate thanh `RawRecord`, goi `pipeline.build_payload(record, registry)`,
   tra ve `payload.model_dump(mode="json")`.
3. Khong dung `ExcelSourceAdapter` hay `grouping` cho luong 1-request-1-response
   (tru khi API van co khai niem "nhieu lan OCR cho 1 GCN" can gop).
