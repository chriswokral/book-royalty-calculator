import csv
from decimal import Decimal
from pathlib import Path

from royalty.calculator import StatementLine
from royalty.fx import statement_currency
from royalty.money import D, round_cent


def write_statement_csv(path: Path, lines: list[StatementLine]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "period",
        "title_id",
        "title_name",
        "format",
        "rate_band",
        "royalty_basis",
        "rate_pct",
        "units_in_band",
        "gross_royalty_usd",
        "currency",
        "fx_rate",
        "notes",
    ]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for line in lines:
            writer.writerow(
                {
                    "period": line.period,
                    "title_id": line.title_id,
                    "title_name": line.title_name,
                    "format": line.format,
                    "rate_band": line.rate_band,
                    "royalty_basis": line.royalty_basis,
                    "rate_pct": f"{line.rate_pct:.4f}".rstrip("0").rstrip("."),
                    "units_in_band": line.units_in_band,
                    "gross_royalty_usd": f"{line.gross_royalty:.2f}",
                    "currency": line.currency,
                    "fx_rate": f"{line.fx_rate:.6f}".rstrip("0").rstrip("."),
                    "notes": line.notes,
                }
            )


def write_summary_txt(
    path: Path,
    author_totals: dict[str, dict],
    terms: dict | None = None,
    fx_rates_used: dict[str, dict[str, Decimal]] | None = None,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    stmt = statement_currency(terms)
    lines: list[str] = []
    lines.append(f"Royalty summary ({stmt})")
    lines.append("=" * 72)
    if fx_rates_used:
        lines.append("FX rates applied (source currency to statement currency):")
        for period in sorted(fx_rates_used.keys()):
            for ccy in sorted(fx_rates_used[period].keys()):
                rate = fx_rates_used[period][ccy]
                lines.append(f"  {period} {ccy}/{stmt}: {rate}")
        lines.append("")
    for aid in sorted(author_totals.keys()):
        at = author_totals[aid]
        lines.append(f"Author: {at['author_name']} ({aid})")
        lines.append(f"  Gross earned:        {fmt_money(at['gross_earned'])}")
        lines.append(f"  Reserve held:        {fmt_money(at['reserve_held'])}")
        lines.append(f"  Reserve released:    {fmt_money(at['reserve_released'])}")
        lines.append(f"  Advance opening:     {fmt_money(at['advance_opening'])}")
        lines.append(f"  Advance recouped:    {fmt_money(at['advance_recouped'])}")
        lines.append(f"  Advance closing:     {fmt_money(at['advance_closing'])}")
        lines.append(f"  Payable:             {fmt_money(at['payable'])}")
        lines.append("")
    with path.open("w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def fmt_money(value) -> str:
    return f"${round_cent(D(value)):.2f}"