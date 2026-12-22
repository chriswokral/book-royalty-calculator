from __future__ import annotations

from decimal import Decimal
from typing import Any

from royalty.money import D, ONE


def statement_currency(terms: dict[str, Any] | None) -> str:
    if not terms:
        return "USD"
    return (terms.get("statement_currency") or "USD").strip().upper()


def resolve_fx_rate(terms: dict[str, Any] | None, period: str, currency: str) -> Decimal | None:
    """Return FX multiplier from row currency into statement currency, or None if missing."""
    stmt_ccy = statement_currency(terms)
    ccy = (currency or stmt_ccy).strip().upper()
    if ccy == stmt_ccy:
        return ONE

    if not terms:
        return None

    period_key = (period or "").strip()
    by_period = terms.get("fx_rates_by_period") or {}
    period_rates = by_period.get(period_key) or {}
    if ccy in period_rates:
        try:
            rate = D(period_rates[ccy])
            return rate if rate > 0 else None
        except Exception:
            return None

    default_rates = terms.get("fx_rates") or {}
    if ccy in default_rates:
        try:
            rate = D(default_rates[ccy])
            return rate if rate > 0 else None
        except Exception:
            return None

    return None


def collect_fx_rates_used(
    terms: dict[str, Any],
    sales_rows: list[dict],
) -> dict[str, dict[str, Decimal]]:
    """Map period -> currency -> rate for foreign currencies appearing in sales."""
    stmt = statement_currency(terms)
    used: dict[str, dict[str, Decimal]] = {}
    for row in sales_rows:
        ccy = (row.get("currency") or stmt).strip().upper()
        if ccy == stmt:
            continue
        period = (row.get("period") or "").strip()
        rate = resolve_fx_rate(terms, period, ccy)
        if rate is not None:
            used.setdefault(period, {})[ccy] = rate
    return used