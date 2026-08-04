"""Adapter doc file Excel xuat tu he thong thu thap (vd 00004.xlsx).

CHI dung cho giai doan phat trien / import du lieu hang loat. Cau truc file:
  - Hang 1: nhan hien thi (tieng Viet, cho nguoi doc)
  - Hang 2: ten key that (khop dung voi ten field trong RawRecord)
  - Hang 3+: du lieu, moi dong la 1 ban ghi; nhieu cot chua chuoi JSON.

Khi co API, thay adapter nay bang mot adapter khac (vd FastAPI request -> RawRecord)
implement cung `SourceAdapter` - pipeline.py va resolvers/ khong doi.

1 dong loi (JSON khong parse duoc, hoac du lieu khong hop le voi RawRecord - vd
gap khi test voi du lieu ngoai 00004.xlsx, xem lich-su-phat-trien.md) chi bi BO
QUA (log warning), KHONG duoc phep lam crash ca file - dung nguyen tac "1 dong
loi khong chan cac dong khac" xuyen suot du an nay.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Iterator

from openpyxl import load_workbook
from pydantic import ValidationError

from land_normalizer.models.raw_record import RawRecord

logger = logging.getLogger(__name__)

_KEY_ROW = 2  # hang chua ten key that (1-indexed)
_DATA_START_ROW = 3

_JSON_LIST_FIELDS = {
    "chu_su_dung",
    "parcels_json",
    "ai_chu_su_dung",
    "ai_chu_cuoi",
    "ai_thua_dat",
    "ai_tai_san",
    "ai_bien_dong",
    "gcn_paths",
}
_JSON_OBJECT_FIELDS = {"nguoi_gui"}


class ExcelSourceAdapter:
    def __init__(self, path: str | Path, sheet_name: str | None = None) -> None:
        self.path = Path(path)
        self.sheet_name = sheet_name

    def iter_records(self) -> Iterator[RawRecord]:
        wb = load_workbook(self.path, data_only=True)
        ws = wb[self.sheet_name] if self.sheet_name else wb.worksheets[0]

        keys = [cell.value for cell in ws[_KEY_ROW]]

        for row_idx, row in enumerate(
            ws.iter_rows(min_row=_DATA_START_ROW), start=_DATA_START_ROW
        ):
            raw: dict[str, Any] = {}
            for key, cell in zip(keys, row):
                if not key:
                    continue
                raw[key] = self._decode(key, cell.value, row_idx)

            if not raw.get("so_gcn"):
                continue  # dong trong / khong co ma GCN, bo qua

            raw["source_row_ref"] = f"{self.path.name}#row{row_idx}"
            try:
                yield RawRecord.model_validate(raw)
            except ValidationError:
                logger.warning(
                    "Bo qua dong %d (so_gcn=%r): du lieu khong hop le voi RawRecord",
                    row_idx,
                    raw.get("so_gcn"),
                    exc_info=True,
                )
                continue

    def _decode(self, key: str, value: Any, row_idx: int) -> Any:
        if key in _JSON_LIST_FIELDS:
            parsed = self._json_loads(key, value, row_idx)
            return parsed if isinstance(parsed, list) else []
        if key in _JSON_OBJECT_FIELDS:
            parsed = self._json_loads(key, value, row_idx)
            return parsed if isinstance(parsed, dict) else None
        return value

    @staticmethod
    def _json_loads(key: str, value: Any, row_idx: int) -> Any:
        if value is None or value == "":
            return None
        if not isinstance(value, str):
            return value
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            logger.warning("Khong parse duoc JSON o cot %r, dong %d: %r", key, row_idx, value)
            return None
