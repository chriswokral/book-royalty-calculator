from __future__ import annotations

import json
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from royalty.fx import resolve_fx_rate, statement_currency
from royalty.money import D, ONE, ZERO, round_cent, split_amount


@dataclass
class StatementLine:
    period: str
    title_id: str
    title_name: str
    format: str
    rate_band: str
    royalty_basis: str
    rate_pct: Decimal
    units_in_band: int
    gross_royalty: Decimal
    currency: str = "USD"
    fx_rate: Decimal = field(default_factory=lambda: ONE)
    notes: str = ""


@dataclass
class TitleLedger:
    title_id: str
    title_name: str
    gross_royalty: Decimal = field(default_factory=lambda: ZERO)
    reserve_held: Decimal = field(default_factory=lambda: ZERO)
    reserve_released: Decimal = field(default_factory=lambda: ZERO)
    advance_opening: Decimal = field(default_factory=lambda: ZERO)
    advance_recouped: Decimal = field(default_factory=lambda: ZERO)
    advance_closing: Decimal = field(default_factory=lambda: ZERO)
    payable_before_split: Decimal = field(default_factory=lambda: ZERO)


def load_terms(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def _escalator_bands(cfg: dict) -> list[dict]:
    bands = cfg.get("escalators")
    if not bands:
        rate = D(cfg.get("rate_pct", 0))
        return [{"up_to_units": None, "rate_pct": rate, "label": "flat"}]
    return bands


def _band_label(band: dict, index: int) -> str:
    label = band.get("label")
    if label:
        return str(label)
    up_to = band.get("up_to_units")
    rate = band.get("rate_pct")
    if up_to is None:
        return f"tier_{index + 1}_above_prior_{rate}pct"
    return f"tier_{index + 1}_up_to_{up_to}_{rate}pct"


def allocate_units_across_bands(
    prior_units: int,
    new_units: int,
    bands: list[dict],
) -> list[tuple[dict, int]]:
    """Return (band, units) slices for new_units sold after prior_units."""
    if new_units <= 0:
        return []

    results: list[tuple[dict, int]] = []
    position = prior_units
    remaining = new_units
    for index, band in enumerate(bands):
        up_to = band.get("up_to_units")
        if up_to is None:
            if remaining > 0:
                results.append((band, remaining))
            break
        ceiling = int(up_to)
        if position >= ceiling:
            continue
        space = ceiling - position
        take = min(space, remaining)
        if take > 0:
            results.append((band, take))
            position += take
            remaining -= take
        if remaining <= 0:
            break
    return results


def _line_meta(row: dict, terms: dict[str, Any] | None) -> tuple[str, Decimal]:
    stmt = statement_currency(terms)
    currency = (row.get("currency") or stmt).strip().upper()
    period = row.get("period", "")
    fx = resolve_fx_rate(terms, period, currency) or ONE
    return currency, fx


def royalty_for_sale_row(
    row: dict,
    title_cfg: dict,
    fmt_cfg: dict,
    prior_units_state: dict[str, int],
    statement_lines: list[StatementLine],
    terms: dict[str, Any] | None = None,
) -> Decimal:
    fmt = row["format"]
    title_id = row["title_id"]
    title_name = title_cfg.get("title_name", title_id)
    period = row["period"]
    units = int(row["units"]) - int(row["returns"])
    if units <= 0:
        return ZERO

    list_price = D(row["list_price"])
    net_receipts = D(row["net_receipts"])
    discount_pct = D(row["discount_pct"])
    rate_basis = fmt_cfg.get("rate_basis", "net")
    high_threshold = D(fmt_cfg.get("high_discount_threshold_pct", 100))
    high_rate = D(fmt_cfg.get("high_discount_rate_pct", fmt_cfg.get("rate_pct", 0)))

    row_currency, fx_rate = _line_meta(row, terms)
    gross = ZERO

    if discount_pct >= high_threshold:
        basis_amount = net_receipts
        rate = high_rate
        band_label = "high_discount"
        line_gross = round_cent(basis_amount * rate / D(100) * fx_rate)
        gross += line_gross
        statement_lines.append(
            StatementLine(
                period=period,
                title_id=title_id,
                title_name=title_name,
                format=fmt,
                rate_band=band_label,
                royalty_basis="net",
                rate_pct=rate,
                units_in_band=units,
                gross_royalty=line_gross,
                currency=row_currency,
                fx_rate=fx_rate,
                notes=f"discount {discount_pct}%",
            )
        )
        if fmt_cfg.get("escalators"):
            prior = prior_units_state.get(
                fmt, int(title_cfg.get("prior_units_sold", {}).get(fmt, 0))
            )
            prior_units_state[fmt] = prior + units
        return gross

    if rate_basis == "list" and fmt_cfg.get("escalators"):
        prior = prior_units_state.get(fmt, int(title_cfg.get("prior_units_sold", {}).get(fmt, 0)))
        bands = _escalator_bands(fmt_cfg)
        slices = allocate_units_across_bands(prior, units, bands)
        prior_units_state[fmt] = prior + units
        for index, (band, band_units) in enumerate(slices):
            rate = D(band["rate_pct"])
            band_gross = round_cent(list_price * D(band_units) * rate / D(100) * fx_rate)
            gross += band_gross
            statement_lines.append(
                StatementLine(
                    period=period,
                    title_id=title_id,
                    title_name=title_name,
                    format=fmt,
                    rate_band=_band_label(band, index),
                    royalty_basis="list",
                    rate_pct=rate,
                    units_in_band=band_units,
                    gross_royalty=band_gross,
                    currency=row_currency,
                    fx_rate=fx_rate,
                )
            )
        return gross

    rate = D(fmt_cfg.get("rate_pct", 0))
    if rate_basis == "list":
        basis_amount = list_price * D(units)
        basis_name = "list"
    else:
        basis_amount = net_receipts
        basis_name = "net"

    line_gross = round_cent(basis_amount * rate / D(100) * fx_rate)
    gross += line_gross
    statement_lines.append(
        StatementLine(
            period=period,
            title_id=title_id,
            title_name=title_name,
            format=fmt,
            rate_band="standard",
            royalty_basis=basis_name,
            rate_pct=rate,
            units_in_band=units,
            gross_royalty=line_gross,
            currency=row_currency,
            fx_rate=fx_rate,
        )
    )
    return gross


def compute_statements(
    terms: dict[str, Any],
    sales_rows: list[dict],
) -> tuple[list[StatementLine], dict[str, TitleLedger], dict[str, dict]]:
    titles = terms.get("titles", {})
    statement_lines: list[StatementLine] = []
    ledgers: dict[str, TitleLedger] = {}
    author_totals: dict[str, dict] = {}

    for title_id, cfg in titles.items():
        ledgers[title_id] = TitleLedger(
            title_id=title_id,
            title_name=cfg.get("title_name", title_id),
            advance_opening=round_cent(D(cfg.get("advance_opening_balance_usd", 0))),
        )

    # Group sales by title
    by_title: dict[str, list[dict]] = {}
    for row in sales_rows:
        by_title.setdefault(row["title_id"], []).append(row)

    prior_units_state: dict[str, dict[str, int]] = {}
    releases_cfg = terms.get("reserve_releases", {})

    for title_id, rows in by_title.items():
        if title_id not in titles:
            continue
        title_cfg = titles[title_id]
        title_gross = ZERO
        title_reserve_hold = ZERO
        title_reserve_release = ZERO

        title_prior = prior_units_state.setdefault(title_id, {})
        for fmt_key, count in title_cfg.get("prior_units_sold", {}).items():
            title_prior.setdefault(fmt_key, int(count))
        for row in sorted(rows, key=lambda r: (r["period"], r["line_no"])):
            fmt = row["format"]
            fmt_cfg = title_cfg.get("formats", {}).get(fmt)
            if not fmt_cfg:
                continue
            line_gross = royalty_for_sale_row(
                row, title_cfg, fmt_cfg, title_prior, statement_lines, terms
            )
            title_gross += line_gross

            if fmt.startswith("print"):
                reserve_pct = D(fmt_cfg.get("reserve_pct", 0))
                if reserve_pct > ZERO:
                    held = round_cent(line_gross * reserve_pct / D(100))
                    title_reserve_hold += held

        # Apply configured reserve releases for this title (by period totals in terms)
        release_entries = releases_cfg.get(title_id, [])
        for entry in release_entries:
            amount = round_cent(D(entry.get("amount_usd", 0)))
            title_reserve_release += amount

        ledger = ledgers[title_id]
        ledger.gross_royalty = round_cent(title_gross)
        ledger.reserve_held = round_cent(title_reserve_hold)
        ledger.reserve_released = round_cent(title_reserve_release)

        net_after_reserve = ledger.gross_royalty - ledger.reserve_held + ledger.reserve_released
        remaining_advance = ledger.advance_opening
        recouped = min(remaining_advance, max(net_after_reserve, ZERO))
        ledger.advance_recouped = round_cent(recouped)
        ledger.advance_closing = round_cent(remaining_advance - recouped)
        ledger.payable_before_split = round_cent(max(net_after_reserve - recouped, ZERO))

        authors = title_cfg.get("authors", [])
        splits = [(a["id"], D(a.get("split_pct", 100))) for a in authors]
        if not splits:
            splits = [("UNATTRIBUTED", D(100))]
            authors = [{"id": "UNATTRIBUTED", "name": "Unattributed", "split_pct": 100}]

        gross_shares = split_amount(ledger.gross_royalty, splits)
        reserve_held_shares = split_amount(ledger.reserve_held, splits)
        reserve_released_shares = split_amount(ledger.reserve_released, splits)
        advance_open_shares = split_amount(ledger.advance_opening, splits)
        advance_recouped_shares = split_amount(ledger.advance_recouped, splits)
        advance_closing_shares = split_amount(ledger.advance_closing, splits)
        payable_shares = split_amount(ledger.payable_before_split, splits)

        for author in authors:
            aid = author["id"]
            name = author.get("name", aid)
            author_totals.setdefault(
                aid,
                {
                    "author_id": aid,
                    "author_name": name,
                    "gross_earned": ZERO,
                    "reserve_held": ZERO,
                    "reserve_released": ZERO,
                    "advance_opening": ZERO,
                    "advance_recouped": ZERO,
                    "advance_closing": ZERO,
                    "payable": ZERO,
                },
            )
            at = author_totals[aid]
            at["gross_earned"] += gross_shares.get(aid, ZERO)
            at["reserve_held"] += reserve_held_shares.get(aid, ZERO)
            at["reserve_released"] += reserve_released_shares.get(aid, ZERO)
            at["advance_opening"] += advance_open_shares.get(aid, ZERO)
            at["advance_recouped"] += advance_recouped_shares.get(aid, ZERO)
            at["advance_closing"] += advance_closing_shares.get(aid, ZERO)
            at["payable"] += payable_shares.get(aid, ZERO)

    return statement_lines, ledgers, author_totals