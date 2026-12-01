from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
ZERO = Decimal("0")
ONE = Decimal("1")
HUNDRED = Decimal("100")


def D(value) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if value is None:
        return ZERO
    return Decimal(str(value))


def round_cent(amount: Decimal) -> Decimal:
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def split_amount(total: Decimal, splits: list[tuple[str, Decimal]]) -> dict[str, Decimal]:
    """Split total by percentage weights; rounded shares always sum to total."""
    if not splits:
        return {}
    weights = [(sid, D(pct)) for sid, pct in splits]
    weight_sum = sum(w for _, w in weights)
    if weight_sum <= ZERO:
        raise ValueError("split percentages must be positive")

    shares: dict[str, Decimal] = {}
    running = ZERO
    for i, (sid, weight) in enumerate(weights):
        if i == len(weights) - 1:
            shares[sid] = round_cent(total - running)
        else:
            portion = round_cent(total * weight / weight_sum)
            shares[sid] = portion
            running += portion
    return shares