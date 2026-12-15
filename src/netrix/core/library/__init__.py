"""Device library: data-driven definitions of device models and their capabilities."""

from netrix.core.library.factory import ModuleError, create_device, install_module, remove_module
from netrix.core.library.registry import DefinitionError, DeviceRegistry, UnknownDeviceError
from netrix.core.library.schema import Category, DeviceDefinition, Feature, ModuleDefinition

__all__ = [
    "Category",
    "DefinitionError",
    "DeviceDefinition",
    "DeviceRegistry",
    "Feature",
    "ModuleDefinition",
    "ModuleError",
    "UnknownDeviceError",
    "create_device",
    "install_module",
    "remove_module",
]
