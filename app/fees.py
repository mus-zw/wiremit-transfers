"""Transfer fee: 3% of the amount, minimum USD 2.00, rounded to the cent."""

from decimal import ROUND_HALF_UP, Decimal

FEE_RATE = Decimal("0.03")
MIN_FEE = Decimal("2.00")
MIN_AMOUNT = Decimal("10.00")
MAX_AMOUNT = Decimal("1000.00")
CENT = Decimal("0.01")


def calculate_fee(amount) -> Decimal:
    """Return the fee for a transfer amount in USD, as a 2-decimal-place Decimal."""
    # Convert floats/ints via str so 66.67 becomes exactly Decimal("66.67").
    if not isinstance(amount, Decimal):
        amount = Decimal(str(amount))

    if not amount.is_finite():
        raise ValueError("amount must be a finite number")
    if amount < MIN_AMOUNT or amount > MAX_AMOUNT:
        raise ValueError(f"amount must be between {MIN_AMOUNT} and {MAX_AMOUNT}")

    # Round to cents with half-up (what people expect for money),
    # then apply the minimum fee.
    fee = (amount * FEE_RATE).quantize(CENT, rounding=ROUND_HALF_UP)
    return max(fee, MIN_FEE)
