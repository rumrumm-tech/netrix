"""Device definitions against reference port tables (data sheets; Packet Tracer to confirm)."""

import pytest
import yaml

from netrix.core.library import (
    Category,
    DefinitionError,
    DeviceRegistry,
    Feature,
    ModuleError,
    UnknownDeviceError,
    create_device,
    install_module,
    remove_module,
)
from netrix.core.library.registry import builtin_definitions_dir
from netrix.core.model import InterfaceKind, Medium

REFERENCE = {
    # id: (onboard interface names, slot count, config kind)
    "cisco.isr.1941": (["GigabitEthernet0/0", "GigabitEthernet0/1"], 2, "router"),
    "cisco.isr.2911": ([f"GigabitEthernet0/{i}" for i in range(3)], 4, "router"),
    "cisco.catalyst.2960-24tt": ([f"FastEthernet0/{i}" for i in range(1, 25)]
                                 + ["GigabitEthernet0/1", "GigabitEthernet0/2", "Vlan1"],
                                 0, "switch"),
    "cisco.catalyst.3560-24ps": ([f"FastEthernet0/{i}" for i in range(1, 25)]
                                 + ["GigabitEthernet0/1", "GigabitEthernet0/2", "Vlan1"],
                                 0, "switch"),
    "generic.pc": (["FastEthernet0"], 0, "host"),
    "generic.laptop": (["FastEthernet0"], 0, "host"),
    "generic.server": (["FastEthernet0"], 0, "host"),
    "generic.access-point": (["Port 0", "Port 1"], 0, "access_point"),
}


@pytest.fixture(scope="module")
def registry():
    return DeviceRegistry.builtin()


def test_all_seven_spec_devices_are_present(registry):
    assert sorted(d.id for d in registry.devices()) == sorted(REFERENCE)
    assert len(registry.by_category(Category.ROUTER)) == 2
    assert len(registry.by_category(Category.SWITCH)) == 2


@pytest.mark.parametrize("device_id", sorted(REFERENCE))
def test_interfaces_match_reference(registry, device_id):
    names, slots, kind = REFERENCE[device_id]
    definition = registry.get(device_id)
    device = create_device(definition, "X1")
    assert list(device.interfaces) == names
    assert len(definition.slots) == slots
    assert device.config.kind == kind
    assert device.model_ref == device_id


def test_every_definition_names_its_sources(registry):
    for definition in registry.devices():
        assert definition.sources


def test_ios_versions_are_verified_only_with_show_version_evidence(registry):
    # A definition is flipped to verified only after `show version` was checked in Packet
    # Tracer, and the evidence is recorded in its sources.
    verified = set()
    for definition in registry.devices():
        if definition.ios is not None and definition.ios.verified:
            assert any("show version" in s for s in definition.sources)
            verified.add(definition.id)
    assert verified == {
        "cisco.isr.1941", "cisco.isr.2911", "cisco.catalyst.2960-24tt", "cisco.catalyst.3560-24ps"
    }


def test_routers_match_packet_tracer_show_version(registry):
    for model_id, image, ports in (
        ("cisco.isr.1941", "c1900-universalk9-mz.SPA.151-1.M4.bin", 2),
        ("cisco.isr.2911", "c2900-universalk9-mz.SPA.151-1.M4.bin", 3),
    ):
        definition = registry.get(model_id)
        assert definition.ios.version == "15.1(4)M4"
        assert definition.ios.image == image
        gig = [n for g in definition.ports for n in g.expand() if n.startswith("GigabitEthernet")]
        assert len(gig) == ports


def test_switch_capabilities_differ(registry):
    c2960 = registry.get("cisco.catalyst.2960-24tt")
    c3560 = registry.get("cisco.catalyst.3560-24ps")
    assert not c2960.has(Feature.IP_ROUTING)
    assert c3560.has(Feature.IP_ROUTING)
    assert c3560.has(Feature.TRUNK_ENCAPSULATION_COMMAND)
    assert not c2960.has(Feature.TRUNK_ENCAPSULATION_COMMAND)


def test_defaults_follow_ios(registry):
    router = create_device(registry.get("cisco.isr.2911"), "R1")
    switch = create_device(registry.get("cisco.catalyst.2960-24tt"), "S1")
    assert all(not i.admin_up for i in router.interfaces.values())  # routers: shutdown
    assert switch.interfaces["FastEthernet0/1"].admin_up
    assert switch.interfaces["FastEthernet0/1"].switchport.mode == "dynamic_auto"
    assert switch.interfaces["Vlan1"].kind is InterfaceKind.SVI
    assert router.interfaces["GigabitEthernet0/0"].switchport is None
    # interfaces are independent copies
    switch.interfaces["FastEthernet0/1"].switchport.access_vlan = 10
    assert switch.interfaces["FastEthernet0/2"].switchport.access_vlan == 1


def test_install_and_remove_serial_module(registry):
    r1 = create_device(registry.get("cisco.isr.2911"), "R1")
    r1 = install_module(r1, registry, "0/2", "HWIC-2T")
    assert r1.modules == {"0/2": "HWIC-2T"}
    serial = r1.interfaces["Serial0/2/1"]
    assert serial.medium is Medium.SERIAL
    assert serial.module_slot == "0/2"
    r1 = remove_module(r1, "0/2")
    assert r1.modules == {}
    assert "Serial0/2/0" not in r1.interfaces


def test_module_errors(registry):
    r1 = create_device(registry.get("cisco.isr.1941"), "R1")
    with pytest.raises(ModuleError, match="no slot"):
        install_module(r1, registry, "0/3", "HWIC-2T")
    r1 = install_module(r1, registry, "0/0", "HWIC-2T")
    with pytest.raises(ModuleError, match="already holds"):
        install_module(r1, registry, "0/0", "HWIC-2T")
    with pytest.raises(ModuleError, match="empty"):
        remove_module(r1, "0/1")
    with pytest.raises(UnknownDeviceError):
        registry.get("cisco.isr.9999")


def _write(directory, name, data):
    (directory / name).write_text(yaml.safe_dump(data), encoding="utf-8")


def _base_definition():
    return yaml.safe_load((builtin_definitions_dir() / "cisco_1941.yaml")
                          .read_text(encoding="utf-8"))


@pytest.mark.parametrize(("change", "message"), [
    (lambda d: d["features"].append("teleport"), "features"),
    (lambda d: d["ports"][0].update(numbers="0/a"), "bad port range"),
    (lambda d: d["ports"][0].update(type="Gigabit"), "unknown interface type"),
    (lambda d: d["ports"].append(dict(d["ports"][0])), "duplicate interface"),
    (lambda d: d.update(extra_field=1), "extra"),
    (lambda d: d["slots"][0].update(accepts=["NIM-ES2"]), "unknown modules"),
])
def test_invalid_definitions_are_rejected(tmp_path, change, message):
    (tmp_path / "modules").mkdir()
    for module in (builtin_definitions_dir() / "modules").glob("*.yaml"):
        (tmp_path / "modules" / module.name).write_text(module.read_text(encoding="utf-8"),
                                                        encoding="utf-8")
    data = _base_definition()
    change(data)
    _write(tmp_path, "bad.yaml", data)
    with pytest.raises(DefinitionError, match=message):
        DeviceRegistry.from_directory(tmp_path)


def test_unsafe_yaml_is_not_executed(tmp_path):
    (tmp_path / "modules").mkdir()
    (tmp_path / "evil.yaml").write_text("!!python/object/apply:os.system ['echo hacked']",
                                        encoding="utf-8")
    with pytest.raises(DefinitionError):
        DeviceRegistry.from_directory(tmp_path)
