"""Shared bounded pagination contracts."""

from pydantic import BaseModel, ConfigDict, Field


class PaginationParams(BaseModel):
    limit: int = Field(default=50, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class Page[T](BaseModel):
    model_config = ConfigDict(from_attributes=True)
    items: list[T]
    total: int
    limit: int
    offset: int
