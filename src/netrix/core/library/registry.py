"""Device registry: loads definitions from YAML and answers capability questions."""

from __future__ import annotations

import logging
from collections.abc import Iterable
from importlib import resources
from pathlib import Path

import yaml
from pydantic import ValidationError

from netrix.core.io.files import read_text_limited
from netrix.core.library.schema import Category, DeviceDefinition, ModuleDefinition

log = logging.getLogger(__name__)
_MAX_DEFINITION_BYTES = 256 * 1024


class DefinitionError(ValueError):
    """A definition file is unreadable or invalid."""


class UnknownDeviceError(KeyError):
    """No definition with the requested id exists."""


def builtin_definitions_dir() -> Path:
    """Directory with the definitions shipped with Netrix."""
    return Path(str(resources.files("netrix") / "data" / "devices"))


def _load_yaml(path: Path) -> object:
    try:
        return yaml.safe_load(read_text_limited(path, _MAX_DEFINITION_BYTES))
    except (OSError, ValueError, yaml.YAMLError) as exc:
        msg = f"{path.name}: {exc}"
        raise DefinitionError(msg) from exc


class DeviceRegistry:
    """In-memory catalogue of device and module definitions."""

    def __init__(self, devices: Iterable[DeviceDefinition] = (),
                 modules: Iterable[ModuleDefinition] = ()) -> None:
        self._devices: dict[str, DeviceDefinition] = {}
        self._modules: dict[str, ModuleDefinition] = {}
        for module in modules:
            if module.id in self._modules:
                msg = f"duplicate module id {module.id}"
                raise DefinitionError(msg)
            self._modules[module.id] = module
        for device in devices:
            self._add_device(device)

    def _add_device(self, device: DeviceDefinition) -> None:
        if device.id in self._devices:
            msg = f"duplicate device id {device.id}"
            raise DefinitionError(msg)
        for slot in device.slots:
            missing = [m for m in slot.accepts if m not in self._modules]
            if missing:
                msg = f"{device.id} slot {slot.name} accepts unknown modules {missing}"
                raise DefinitionError(msg)
        self._devices[device.id] = device

    @classmethod
    def from_directory(cls, directory: Path) -> DeviceRegistry:
        """Load ``*.yaml`` device files and ``modules/*.yaml`` module files."""
        modules = [cls._parse(ModuleDefinition, p)
                   for p in sorted((directory / "modules").glob("*.yaml"))]
        devices = [cls._parse(DeviceDefinition, p) for p in sorted(directory.glob("*.yaml"))]
        log.info("device library loaded",
                 extra={"devices": len(devices), "modules": len(modules)})
        return cls(devices, modules)

    @classmethod
    def builtin(cls) -> DeviceRegistry:
        """Registry with the definitions shipped with Netrix."""
        return cls.from_directory(builtin_definitions_dir())

    @staticmethod
    def _parse[T: (DeviceDefinition, ModuleDefinition)](kind: type[T], path: Path) -> T:
        data = _load_yaml(path)
        try:
            return kind.model_validate(data)
        except ValidationError as exc:
            msg = f"{path.name}: {exc}"
            raise DefinitionError(msg) from exc

    # --- queries -------------------------------------------------------------------------

    def get(self, device_id: str) -> DeviceDefinition:
        try:
            return self._devices[device_id]
        except KeyError:
            raise UnknownDeviceError(device_id) from None

    def module(self, module_id: str) -> ModuleDefinition:
        try:
            return self._modules[module_id]
        except KeyError:
            raise UnknownDeviceError(module_id) from None

    def devices(self) -> list[DeviceDefinition]:
        return list(self._devices.values())

    def by_category(self, category: Category) -> list[DeviceDefinition]:
        return [d for d in self._devices.values() if d.category is category]

    def __contains__(self, device_id: object) -> bool:
        return device_id in self._devices

    def __len__(self) -> int:
        return len(self._devices)
