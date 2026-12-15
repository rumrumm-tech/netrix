import pytest
from pydantic import TypeAdapter, ValidationError

from netrix.core.model.text import Hostname, SingleLine, VlanName, suggest_hostname

hostname = TypeAdapter(Hostname)
single = TypeAdapter(SingleLine)
vlan_name = TypeAdapter(VlanName)


@pytest.mark.parametrize("name", ["R1", "Core-SW1", "a", "x" * 63, "Router-2911"])
def test_valid_hostnames(name):
    assert hostname.validate_python(name) == name


@pytest.mark.parametrize("name", ["", "1R", "-R1", "R1-", "Şube", "R 1", "R1\nshutdown",
                                  "x" * 64, "R_1"])
def test_invalid_hostnames(name):
    with pytest.raises(ValidationError):
        hostname.validate_python(name)


@pytest.mark.parametrize(("text", "expected"), [
    ("Şube Router", "Sube-Router"),
    ("İstanbul_Çekirdek", "Istanbul-Cekirdek"),
    ("ığüşöç", "igusoc"),
    ("123 Router", "Router"),
    ("!!!", "Device"),
    ("a" * 100, "a" * 63),
])
def test_suggest_hostname(text, expected):
    suggestion = suggest_hostname(text)
    assert suggestion == expected
    hostname.validate_python(suggestion)


def test_single_line_rejects_injection():
    with pytest.raises(ValidationError):
        single.validate_python("Uplink\nno ip routing")
    with pytest.raises(ValidationError):
        single.validate_python("tab\there")
    assert single.validate_python("  Öğrenci laboratuvarı  ") == "Öğrenci laboratuvarı"


def test_single_line_length_limit():
    with pytest.raises(ValidationError):
        single.validate_python("x" * 241)


def test_vlan_names():
    assert vlan_name.validate_python("OGRENCI_1") == "OGRENCI_1"
    for bad in ["", "two words", "x" * 33, "Öğrenci"]:
        with pytest.raises(ValidationError):
            vlan_name.validate_python(bad)
