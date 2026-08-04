"""UI nho de xem/test payload sinh ra tu land_normalizer, khong phai san pham cuoi.

Chay: streamlit run app/streamlit_app.py

Muc dich: cho phep chon nguon du lieu (file Excel), tao don (payload) cho TOAN BO
du lieu hoac cho 1 dong rieng le, va xem ket qua (payload JSON + log resolve tung
field - dung luon FieldResult.confidence/source/note da co san trong pipeline).

Day la cong cu dev/QA, KHONG di qua ingestion "API" tuong lai - goi thang
grouping.group_by_so_gcn + pipeline.build_payload, dung cach CLI (cli.py) da lam.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from land_normalizer.grouping.attempt_selector import group_by_so_gcn  # noqa: E402
from land_normalizer.ingestion.excel_source import ExcelSourceAdapter  # noqa: E402
from land_normalizer.models.raw_record import RawRecord  # noqa: E402
from land_normalizer.pipeline import BuildResult, build_payload  # noqa: E402
from land_normalizer.registry import build_default_registry  # noqa: E402

DATA_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DATA_RAW_DIR.mkdir(parents=True, exist_ok=True)

st.set_page_config(page_title="Land Normalizer", layout="wide")


@st.cache_resource
def _registry():
    return build_default_registry()


@st.cache_data(show_spinner=False)
def _load_groups(path_str: str, _mtime: float) -> dict[str, list[RawRecord]]:
    """`_mtime` chi de lam cache-key thay doi khi file duoc ghi de (upload trung ten)."""
    records = list(ExcelSourceAdapter(Path(path_str)).iter_records())
    return group_by_so_gcn(records)


def _build_one(so_gcn: str, attempts: list[RawRecord]) -> BuildResult:
    return build_payload(attempts, registry=_registry())


def _coverage_row(result: BuildResult, total_fields: int) -> dict:
    resolved = total_fields - len(result.missing_fields)
    return {
        "so_gcn": result.so_gcn,
        "Đã resolve": f"{resolved}/{total_fields}",
        "Field còn thiếu": ", ".join(result.missing_fields) or "—",
    }


def _render_result(result: BuildResult) -> None:
    col_payload, col_log = st.columns([3, 2])

    with col_payload:
        st.markdown("**Payload (đơn) đã tạo**")
        payload_json = result.payload.model_dump(mode="json")
        st.json(payload_json, expanded=2)
        st.download_button(
            "Tải payload.json",
            data=json.dumps(payload_json, ensure_ascii=False, indent=2),
            file_name=f"{result.so_gcn}.json",
            mime="application/json",
            key=f"dl-{result.so_gcn}",
        )

    with col_log:
        st.markdown("**Log resolve (nguồn từng field)**")
        log_rows = [
            {
                "Field": entry.field_path,
                "Có giá trị": "✓" if entry.result.value is not None else "—",
                "Độ tin cậy": entry.result.confidence,
                "Nguồn": entry.result.source or "",
                "Ghi chú": entry.result.note or "",
            }
            for entry in result.resolutions
        ]
        st.dataframe(pd.DataFrame(log_rows), width="stretch", hide_index=True)


def _render_raw_attempts(so_gcn: str, attempts: list[RawRecord]) -> None:
    with st.expander(f"Xem dữ liệu nguồn ({len(attempts)} attempt) cho {so_gcn}"):
        for i, attempt in enumerate(attempts):
            st.markdown(f"`attempts[{i}]`" + (f" — {attempt.source_row_ref}" if attempt.source_row_ref else ""))
            st.json(attempt.model_dump(mode="json"), expanded=False)


def main() -> None:
    st.title("Land Normalizer — xem & test payload")
    st.caption(
        "Công cụ dev/QA: chọn file Excel nguồn, tạo đơn cho toàn bộ hoặc 1 GCN, "
        "xem payload sinh ra kèm log resolve từng field."
    )

    st.sidebar.header("1. Nguồn dữ liệu")
    existing_files = sorted(DATA_RAW_DIR.glob("*.xlsx"))
    uploaded = st.sidebar.file_uploader("Tải file Excel mới", type=["xlsx"])
    if uploaded is not None:
        dest = DATA_RAW_DIR / uploaded.name
        dest.write_bytes(uploaded.getvalue())
        st.sidebar.success(f"Đã lưu {dest.name} vào data/raw/")
        existing_files = sorted(DATA_RAW_DIR.glob("*.xlsx"))

    if not existing_files:
        st.info("Chưa có file .xlsx nào trong `data/raw/`. Tải lên 1 file ở thanh bên để bắt đầu.")
        return

    chosen_path = st.sidebar.selectbox(
        "Chọn file trong data/raw/", existing_files, format_func=lambda p: p.name
    )

    groups = _load_groups(str(chosen_path), chosen_path.stat().st_mtime)
    so_gcn_list = sorted(groups.keys())
    st.sidebar.metric("Số bản ghi (GCN) trong file", len(so_gcn_list))

    results_key = f"results::{chosen_path.name}"
    st.session_state.setdefault(results_key, {})
    results: dict[str, BuildResult] = st.session_state[results_key]

    st.sidebar.header("2. Tạo đơn")
    if st.sidebar.button("Tạo đơn cho TOÀN BỘ dữ liệu", type="primary", width="stretch"):
        with st.spinner(f"Đang tạo đơn cho {len(so_gcn_list)} GCN..."):
            for so_gcn, attempts in groups.items():
                results[so_gcn] = _build_one(so_gcn, attempts)
        st.sidebar.success(f"Đã tạo {len(results)} đơn.")

    st.sidebar.markdown("— hoặc —")
    selected_gcn = st.sidebar.selectbox("Chọn 1 dòng dữ liệu (so_gcn)", so_gcn_list)
    if st.sidebar.button("Tạo đơn cho dòng này", width="stretch"):
        with st.spinner(f"Đang tạo đơn cho {selected_gcn}..."):
            results[selected_gcn] = _build_one(selected_gcn, groups[selected_gcn])
        st.sidebar.success(f"Đã tạo đơn cho {selected_gcn}.")

    if not results:
        st.info("Bấm 1 trong 2 nút ở thanh bên (mục 2) để bắt đầu tạo đơn.")
        return

    registry = _registry()
    total_fields = len(registry.field_paths())

    tab_overview, tab_detail = st.tabs(["Tổng quan", "Chi tiết 1 GCN"])

    with tab_overview:
        st.subheader(f"{len(results)}/{len(so_gcn_list)} GCN đã tạo đơn")
        rows = [_coverage_row(r, total_fields) for r in results.values()]
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    with tab_detail:
        gcn_for_detail = st.selectbox("Xem chi tiết GCN", sorted(results.keys()), key="detail_select")
        result = results[gcn_for_detail]
        _render_raw_attempts(gcn_for_detail, groups[gcn_for_detail])
        _render_result(result)


if __name__ == "__main__":
    main()
