"""CLI dev: chay pipeline tren file Excel va xem ket qua + do phu (coverage) resolver.

Vi du:
    python -m land_normalizer run --input data/raw/00004.xlsx --out data/out
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from land_normalizer.ingestion.excel_source import ExcelSourceAdapter
from land_normalizer.pipeline import run_from_records
from land_normalizer.registry import build_default_registry


def _cmd_run(args: argparse.Namespace) -> None:
    adapter = ExcelSourceAdapter(args.input)
    registry = build_default_registry()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    total = 0
    for build_result in run_from_records(adapter.iter_records(), registry=registry):
        total += 1
        out_path = out_dir / f"{build_result.so_gcn}.json"
        out_path.write_text(
            json.dumps(build_result.payload.model_dump(mode="json"), ensure_ascii=False, indent=4),
            encoding="utf-8",
        )
        resolved = [r.field_path for r in build_result.resolutions if r.result.value is not None]
        print(f"[{build_result.so_gcn}] -> {out_path}")
        print(f"  resolved ({len(resolved)}/{len(registry.field_paths())}): {resolved}")
        if build_result.missing_fields:
            print(f"  missing: {build_result.missing_fields}")

    print(f"\nTong so ban ghi da xu ly: {total}")
    print(f"So field da co resolver: {len(registry.field_paths())} -> {registry.field_paths()}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="land-normalizer")
    sub = parser.add_subparsers(dest="command", required=True)

    run_parser = sub.add_parser("run", help="Chay pipeline tren 1 file Excel")
    run_parser.add_argument("--input", required=True, help="Duong dan file .xlsx nguon")
    run_parser.add_argument("--out", default="data/out", help="Thu muc ghi payload.json ket qua")
    run_parser.set_defaults(func=_cmd_run)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    sys.exit(main())
