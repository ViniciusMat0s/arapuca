"""Persistence metadata foundation tests."""

from app.models.base import Base


def test_declarative_base_exposes_metadata() -> None:
    assert Base.metadata.tables == {}
