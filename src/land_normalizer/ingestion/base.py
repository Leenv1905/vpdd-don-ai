"""Interface chung cho moi nguon du lieu dau vao.

Excel (giai doan phat trien) va API (giai doan production) deu phai tra ve
`RawRecord` - core pipeline khong biet va khong quan tam du lieu den tu dau.
Khi co API that, chi can them 1 class moi implement SourceAdapter (vd trong
`land_normalizer/ingestion/api_source.py`), khong sua gi trong resolvers/pipeline.
"""

from __future__ import annotations

from typing import Iterator, Protocol

from land_normalizer.models.raw_record import RawRecord


class SourceAdapter(Protocol):
    def iter_records(self) -> Iterator[RawRecord]:
        """Yield tung RawRecord mot. Khong gop/loc theo so_gcn o day -
        viec do thuoc ve `grouping/attempt_selector.py`."""
        ...
