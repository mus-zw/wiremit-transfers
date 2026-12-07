"""Expected fees for the rule: 3% of amount, minimum USD 2.00, rounded to cents."""

from decimal import Decimal

import pytest

from app.fees import calculate_fee


@pytest.mark.parametrize(
    "amount, expected",
    [
        (Decimal("10.00"), Decimal("2.00")),    # minimum amount -> minimum fee
        (Decimal("50.00"), Decimal("2.00")),    # 1.50 raised to the minimum
        (Decimal("66.66"), Decimal("2.00")),    # 1.9998 -> 2.00
        (Decimal("66.67"), Decimal("2.00")),    # 2.0001 -> 2.00: we round, we do not ceil
        (Decimal("66.84"), Decimal("2.01")),    # 2.0052 -> 2.01: first fee above the minimum
        (Decimal("83.50"), Decimal("2.51")),    # 2.505 -> 2.51: half-up (banker's/float gives 2.50)
        (Decimal("100.00"), Decimal("3.00")),   # 3%, not 30%
        (Decimal("1000.00"), Decimal("30.00")), # maximum amount
    ],
)
def test_calculate_fee(amount, expected):
    fee = calculate_fee(amount)
    assert fee == expected
    assert isinstance(fee, Decimal)
    assert fee.as_tuple().exponent == -2  # always exactly 2 decimal places


def test_float_input_is_converted_safely():
    # Decimal(str(66.67)) is exactly 66.67; Decimal(66.67) would carry float noise.
    assert calculate_fee(66.67) == Decimal("2.00")


@pytest.mark.parametrize("amount", [Decimal("9.99"), Decimal("1000.01"), Decimal("NaN")])
def test_invalid_amount_raises(amount):
    with pytest.raises(ValueError):
        calculate_fee(amount)
