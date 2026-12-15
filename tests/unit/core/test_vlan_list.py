import pytest

from netrix.core.analysis.vlans import VlanListError, parse_vlan_list
from netrix.core.config import vlan_ranges


@pytest.mark.parametrize(("text", "vlans"), [
    ("", None), (" ALL ", None), ("none", []), ("10", [10]), ("10, 20-22", [10, 20, 21, 22]),
    ("5,3,5", [3, 5]), ("1-4094", list(range(1, 4095))),
])
def test_parse(text, vlans):
    assert parse_vlan_list(text) == vlans


@pytest.mark.parametrize("text", ["0", "4095", "10-5", "a", "10,", "1--3", "-3", "3-"])
def test_rejects(text):
    with pytest.raises(VlanListError):
        parse_vlan_list(text)


def test_round_trip_with_ranges():
    vlans = [1, 2, 3, 10, 20, 21, 100]
    assert parse_vlan_list(vlan_ranges(vlans)) == vlans
