#!/usr/bin/env python3
"""CLI for book royalty statement generation."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from royalty.calculator import compute_statements, load_terms
from royalty.fx import collect_fx_rates_used
from royalty.output import write_statement_csv, write_summary_txt
from royalty.validation import (
    validate_sales,
    write_validation_report,
)


def load_sales(path: Path) -> tuple[list[str] | None, list[dict]]:
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        fieldnames = list(reader.fieldnames or [])
        return reader.fieldnames, list(reader)


def build_format_map(terms: dict) -> dict[str, set[str]]:
    result: dict[str, set[str]] = {}
    for title_id, cfg in terms.get("titles", {}).items():
        result[title_id] = set(cfg.get("formats", {}).keys())
    return result


def run(terms_path: Path, sales_path: Path, out_dir: Path) -> int:
    terms = load_terms(terms_path)
    known_titles = set(terms.get("titles", {}).keys())
    known_formats = build_format_map(terms)

    fieldnames, raw_rows = load_sales(sales_path)
    issues, sales_rows = validate_sales(
        raw_rows, fieldnames, known_titles, known_formats, terms
    )

    report_path = out_dir / "validation_report.txt"
    write_validation_report(report_path, issues)
    if issues:
        print(
            f"Sales validation failed with {len(issues)} issue(s). "
            f"See {report_path}.",
            file=sys.stderr,
        )
        for item in issues:
            print(f"  - {item}", file=sys.stderr)
        return 1

    statement_lines, _ledgers, author_totals = compute_statements(terms, sales_rows)

    fx_used = collect_fx_rates_used(terms, sales_rows)
    write_statement_csv(out_dir / "royalty_statement.csv", statement_lines)
    write_summary_txt(out_dir / "royalty_summary.txt", author_totals, terms, fx_used)
    print(f"Wrote {out_dir / 'royalty_statement.csv'}")
    print(f"Wrote {out_dir / 'royalty_summary.txt'}")
    print(f"Wrote {report_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Book royalty statement calculator")
    parser.add_argument("--terms", required=True, type=Path, help="contract_terms.json")
    parser.add_argument("--sales", required=True, type=Path, help="sales.csv")
    parser.add_argument("--out", required=True, type=Path, help="output directory")
    args = parser.parse_args(argv)
    return run(args.terms, args.sales, args.out)


if __name__ == "__main__":
    raise SystemExit(main())