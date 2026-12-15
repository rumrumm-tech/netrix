"""Base class and shared small types for model objects."""

from __future__ import annotations

import math
import uuid
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


class ModelBase(BaseModel):
    """Strict base: unknown fields are errors, assignments are validated."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True)


def new_id() -> uuid.UUID:
    """Return a fresh random identifier."""
    return uuid.uuid4()


def _finite(value: float) -> float:
    if not math.isfinite(value):
        msg = "coordinate must be a finite number"
        raise ValueError(msg)
    return value


Coordinate = Annotated[float, Field(ge=-1_000_000, le=1_000_000), AfterValidator(_finite)]
VlanId = Annotated[int, Field(ge=1, le=4094)]


class Point(ModelBase):
    """Position of a device in the workspace (scene units)."""

    x: Coordinate = 0.0
    y: Coordinate = 0.0
