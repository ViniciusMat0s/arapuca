"""Strict administrative configuration and ID-only dispatch contracts."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EnvironmentCreate(StrictRequest):
    name: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9 _-]*$")
    status: Literal["active", "disabled"] = "disabled"


class EnvironmentState(StrictRequest):
    status: Literal["active", "disabled"]


class TargetCreate(StrictRequest):
    profile_key: str = Field(min_length=1, max_length=64, pattern=r"^[a-z][a-z0-9-]*$")
    authorization_ref: str = Field(
        min_length=3, max_length=120, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]*$"
    )
    enabled: bool = False


class TargetState(StrictRequest):
    enabled: bool


class TargetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    environment_id: UUID
    profile_key: str | None
    protocol: str
    port: int
    enabled: bool


class TaskTargetReference(StrictRequest):
    environment_id: UUID
    target_id: UUID
    campaign_id: UUID


class ProbeResponse(BaseModel):
    protocol: str
    status: int | None
    received_bytes: int
