"""Shared SQLAlchemy declarative metadata for later persistence phases."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for explicitly modeled database entities."""
