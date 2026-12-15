"""Configuration generation (IOS CLI text). Output is for review; it is never executed."""

from netrix.core.config.generator import (
    ConfigGenerator,
    ConfigLine,
    DeviceConfigText,
    GenerationError,
    vlan_ranges,
)

__all__ = ["ConfigGenerator", "ConfigLine", "DeviceConfigText", "GenerationError", "vlan_ranges"]
