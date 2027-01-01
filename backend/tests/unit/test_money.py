import pytest

from localledger.domain.money import AmountFormatError, parse_german_amount


@pytest.mark.parametrize(
    ("text", "cents"),
    [
        ("-36,17", -3617),
        ("5.235,35", 523535),
        ("-1.250,00", -125000),
        ("1.234.567,89", 123456789),
        ("8,99", 899),
        ("0,01", 1),
        ("-0,5", -50),
        ("12", 1200),
        ("+3,50", 350),
        (" -3,50 ", -350),
    ],
)
def test_parses_german_amounts_to_cents(text: str, cents: int) -> None:
    result = parse_german_amount(text)
    assert result == cents
    assert isinstance(result, int)


@pytest.mark.parametrize(
    "text",
    ["", "n/a", "1,234", "1.23", "12.34,5", "1,2,3", "abc", "1.2345,00", "--1,00", "1 234,00"],
)
def test_rejects_invalid_amounts(text: str) -> None:
    with pytest.raises(AmountFormatError):
        parse_german_amount(text)


def test_no_float_rounding_errors() -> None:
    # 0.1 + 0.2 style issues must not appear.
    assert parse_german_amount("0,10") + parse_german_amount("0,20") == 30
    assert parse_german_amount("1.000.000,07") == 100000007
