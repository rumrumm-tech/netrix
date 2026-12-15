"""Connections between two device interfaces."""

from __future__ import annotations

import uuid
from enum import StrEnum
from typing import Literal, Self

from pydantic import Field, model_validator

from netrix.core.model.base import ModelBase, new_id


class CableType(StrEnum):
    COPPER_STRAIGHT = "copper_straight"
    COPPER_CROSSOVER = "copper_crossover"
    SERIAL = "serial"
    FIBER = "fiber"
    CONSOLE = "console"
    WIRELESS = "wireless"


class Endpoint(ModelBase):
    """One end of a link: a device and one of its interfaces (canonical name)."""

    device_id: uuid.UUID
    interface: str = Field(min_length=1, max_length=64)


class Link(ModelBase):
    """A cable between two interfaces. Links are the only place connections are stored."""

    id: uuid.UUID = Field(default_factory=new_id)
    a: Endpoint
    b: Endpoint
    cable: CableType
    dce_end: Literal["a", "b"] | None = None

    @model_validator(mode="after")
    def _distinct_ends(self) -> Self:
        if self.a == self.b:
            msg = "a link cannot connect an interface to itself"
            raise ValueError(msg)
        if self.dce_end is not None and self.cable is not CableType.SERIAL:
            msg = "only serial links have a DCE end"
            raise ValueError(msg)
        return self

    def endpoints(self) -> tuple[Endpoint, Endpoint]:
        return (self.a, self.b)
