from __future__ import annotations

from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture()
def sample_xlsx_path() -> Path:
    return Path(__file__).parent.parent / "data" / "raw" / "00004.xlsx"


@pytest.fixture()
def expected_payload_path() -> Path:
    return FIXTURES_DIR / "00004" / "expected_payload.json"
