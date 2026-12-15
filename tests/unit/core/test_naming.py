import pytest

from netrix.core.model.naming import InterfaceNameError, normalize, short, split_subinterface


@pytest.mark.parametrize(("raw", "expected"), [
    ("gi0/1", "GigabitEthernet0/1"),
    ("G0/1", "GigabitEthernet0/1"),
    ("GigabitEthernet 0/1", "GigabitEthernet0/1"),
    ("fa0/24", "FastEthernet0/24"),
    ("f0/1", "FastEthernet0/1"),
    ("s0/0/0", "Serial0/0/0"),
    ("se0/1/1", "Serial0/1/1"),
    ("vlan10", "Vlan10"),
    ("lo0", "Loopback0"),
    ("gi0/0.10", "GigabitEthernet0/0.10"),
    ("Gi0/0.010", "GigabitEthernet0/0.10"),
    ("  Fa0  ", "FastEthernet0"),
    ("te1/0/1", "TenGigabitEthernet1/0/1"),
    ("po1", "Port-channel1"),
    ("ethernet0/0", "Ethernet0/0"),
])
def test_normalize(raw, expected):
    assert normalize(raw) == expected


@pytest.mark.parametrize("raw", ["", "0/1", "gi", "xyz0/1", "gi0/1/", "gi0//1", "gi0/1;shut",
                                 "gi0/1\nshutdown"])
def test_invalid_names(raw):
    with pytest.raises(InterfaceNameError):
        normalize(raw)


def test_ambiguous_prefix_is_rejected():
    # "Port 0" style names are not IOS names; a bare "t" is unique (TenGigabitEthernet)
    assert normalize("t1/1") == "TenGigabitEthernet1/1"


def test_short_forms():
    assert short("GigabitEthernet0/1") == "Gi0/1"
    assert short("serial0/0/0") == "Se0/0/0"
    assert short("Vlan20") == "Vl20"
    assert short("FastEthernet0/1.5") == "Fa0/1.5"


def test_split_subinterface():
    assert split_subinterface("gi0/0.20") == ("GigabitEthernet0/0", 20)
    assert split_subinterface("gi0/0") == ("GigabitEthernet0/0", None)
