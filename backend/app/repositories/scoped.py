"""Repository helpers that require an explicit authorization predicate."""

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.schemas.pagination import Page


class ScopedRepository[ModelT: Any]:
    def __init__(self, model: type[ModelT]) -> None:
        self.model = model

    async def list_page(
        self,
        session: AsyncSession,
        *,
        scope: ColumnElement[bool],
        limit: int,
        offset: int,
    ) -> Page[ModelT]:
        """List rows only under the service-supplied authorization predicate."""
        items: list[ModelT] = list(
            (
                await session.scalars(select(self.model).where(scope).limit(limit).offset(offset))
            ).all()
        )
        total = int(
            await session.scalar(select(func.count()).select_from(self.model).where(scope)) or 0
        )
        return Page[ModelT](items=items, total=total, limit=limit, offset=offset)
