import pytest

from netrix.core.analysis.addressing import (
    AddressInputError,
    parse_address,
    parse_interface_address,
)


@pytest.mark.parametrize(("text", "expected"), [
    ("192.168.1.1/24", "192.168.1.1/24"),
    ("192.168.1.1 255.255.255.0", "192.168.1.1/24"),
    ("  10.0.0.1   255.255.255.252 ", "10.0.0.1/30"),
    ("10.0.0.0/31", "10.0.0.0/31"),
    ("1.1.1.1/32", "1.1.1.1/32"),
])
def test_valid(text, expected):
    assert str(parse_interface_address(text)) == expected


@pytest.mark.parametrize("text", ["192.168.1.1", "192.168.1.0/24", "192.168.1.255/24",
                                  "300.1.1.1/24", "10.0.0.1/33", "10.0.0.1 255.0.255.0", "abc"])
def test_invalid(text):
    with pytest.raises(AddressInputError):
        parse_interface_address(text)


def test_empty_means_none():
    assert parse_interface_address("  ") is None
    assert parse_address("") is None
    assert str(parse_address(" 10.0.0.1 ")) == "10.0.0.1"
    with pytest.raises(AddressInputError):
        parse_address("10.0.0")
