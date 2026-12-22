import csv
from collections import Counter
from decimal import Decimal
from pathlib import Path

from royalty.fx import resolve_fx_rate, statement_currency
from royalty.money import D

REQUIRED_COLUMNS = [
    "period",
    "title_id",
    "format",
    "channel",
    "units",
    "returns",
    "list_price",
    "net_receipts",
    "discount_pct",
    "currency",
]


def read_sales_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        return list(reader)


def validate_sales(
    rows: list[dict],
    fieldnames: list[str] | None,
    known_titles: set[str],
    known_formats: dict[str, set[str]],
    terms: dict | None = None,
) -> tuple[list[str], list[dict]]:
    issues: list[str] = []
    normalized: list[dict] = []

    if fieldnames is None:
        issues.append("CSV has no header row.")
        return issues, normalized

    missing = [c for c in REQUIRED_COLUMNS if c not in fieldnames]
    for col in missing:
        issues.append(f"Missing required column: {col}")
    if missing:
        return issues, normalized

    row_keys: list[tuple] = []
    for idx, row in enumerate(rows, start=2):
        period = (row.get("period") or "").strip()
        title_id = (row.get("title_id") or "").strip()
        fmt = (row.get("format") or "").strip()
        channel = (row.get("channel") or "").strip()

        if title_id and title_id not in known_titles:
            issues.append(f"Line {idx}: unknown title_id '{title_id}'.")
        if title_id in known_formats and fmt and fmt not in known_formats[title_id]:
            issues.append(
                f"Line {idx}: unknown format '{fmt}' for title '{title_id}'."
            )

        try:
            units = int(row.get("units", "0"))
            returns = int(row.get("returns", "0"))
        except ValueError:
            issues.append(f"Line {idx}: units/returns must be integers.")
            continue

        if units < 0 or returns < 0:
            issues.append(f"Line {idx}: negative units or returns not allowed.")
        if returns > units:
            issues.append(f"Line {idx}: returns exceed units.")

        try:
            list_price = D(row.get("list_price", "0"))
            net_receipts = D(row.get("net_receipts", "0"))
            discount_pct = D(row.get("discount_pct", "0"))
        except Exception:
            issues.append(f"Line {idx}: invalid numeric field.")
            continue

        stmt_ccy = statement_currency(terms)
        currency = (row.get("currency") or "").strip().upper() or stmt_ccy
        if currency != stmt_ccy:
            fx = resolve_fx_rate(terms, period, currency)
            if fx is None:
                issues.append(
                    f"Line {idx}: missing or non-positive FX rate for currency "
                    f"'{currency}' (period '{period}')."
                )

        effective_units = max(units - returns, 0)
        max_net = list_price * D(effective_units)
        if net_receipts > max_net and effective_units > 0:
            issues.append(
                f"Line {idx}: net_receipts {net_receipts} exceeds list_price*units "
                f"({max_net})."
            )

        key = tuple((row.get(c) or "").strip() for c in REQUIRED_COLUMNS)
        row_keys.append(key)
        normalized.append(
            {
                "period": period,
                "title_id": title_id,
                "format": fmt,
                "channel": channel,
                "units": units,
                "returns": returns,
                "list_price": list_price,
                "net_receipts": net_receipts,
                "discount_pct": discount_pct,
                "currency": currency,
                "line_no": idx,
            }
        )

    counts = Counter(row_keys)
    for key, count in counts.items():
        if count > 1:
            issues.append(f"Duplicate row ({count} copies): {key}.")

    return issues, normalized


def write_validation_report(path: Path, issues: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        if not issues:
            fh.write("Validation passed: no issues found.\n")
        else:
            fh.write(f"Validation failed with {len(issues)} issue(s):\n")
            for item in issues:
                fh.write(f"- {item}\n")