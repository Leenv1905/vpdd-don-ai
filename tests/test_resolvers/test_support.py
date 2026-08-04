from __future__ import annotations

import pytest

from land_normalizer.models.raw_record import RawRecord
from land_normalizer.resolvers.support import first_non_empty, to_bool


def test_first_non_empty_skips_blank_values() -> None:
    attempts = [
        RawRecord(so_gcn="A", ai_gcn_so_vao_so=""),
        RawRecord(so_gcn="A", ai_gcn_so_vao_so=None),
        RawRecord(so_gcn="A", ai_gcn_so_vao_so="13079 2000"),
    ]

    value, idx = first_non_empty(attempts, lambda r: r.ai_gcn_so_vao_so)

    assert value == "13079 2000"
    assert idx == 2


def test_first_non_empty_returns_none_when_all_blank() -> None:
    attempts = [RawRecord(so_gcn="A"), RawRecord(so_gcn="A")]

    value, idx = first_non_empty(attempts, lambda r: r.ai_gcn_so_vao_so)

    assert value is None
    assert idx is None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (True, True),
        (False, False),
        ("true", True),
        ("False", False),
        ("1", True),
        ("0", False),
        ("", None),
        (None, None),
        ("không rõ", None),  # OCR tra ve rac - khong doan, tra None
    ],
)
def test_to_bool(raw: object, expected: bool | None) -> None:
    assert to_bool(raw) is expected
