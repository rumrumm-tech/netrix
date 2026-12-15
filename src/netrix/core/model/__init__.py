"""The normalized Netrix topology model (Pydantic v2)."""

from netrix.core.model.base import Point, new_id
from netrix.core.model.device import (
    AccessPointConfig,
    Device,
    HostConfig,
    Origin,
    OriginSource,
    OspfConfig,
    OspfNetwork,
    RouterConfig,
    StaticRoute,
    SwitchConfig,
)
from netrix.core.model.interface import Interface, InterfaceKind, Medium, Switchport
from netrix.core.model.link import CableType, Endpoint, Link
from netrix.core.model.project import (
    CURRENT_SCHEMA_VERSION,
    AddressPlan,
    Project,
    ProjectMeta,
    VlanDef,
)

__all__ = [
    "CURRENT_SCHEMA_VERSION",
    "AccessPointConfig",
    "AddressPlan",
    "CableType",
    "Device",
    "Endpoint",
    "HostConfig",
    "Interface",
    "InterfaceKind",
    "Link",
    "Medium",
    "Origin",
    "OriginSource",
    "OspfConfig",
    "OspfNetwork",
    "Point",
    "Project",
    "ProjectMeta",
    "RouterConfig",
    "StaticRoute",
    "SwitchConfig",
    "Switchport",
    "VlanDef",
    "new_id",
]
