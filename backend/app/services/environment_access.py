"""Default-deny environment authorization at the service boundary."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Environment, Permission, RolePermission, User, UserRole


class EnvironmentAccessDenied(Exception):
    """Raised without disclosing whether a user or environment exists."""


@dataclass(frozen=True)
class AuthorizedEnvironmentScope:
    environment_id: UUID
    user_id: UUID
    permission_key: str


class EnvironmentAccessService:
    async def require_permission(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        environment_id: UUID,
        permission_key: str,
    ) -> AuthorizedEnvironmentScope:
        owner = await session.scalar(
            select(Environment.id)
            .join(User, User.id == Environment.owner_user_id)
            .where(
                Environment.id == environment_id,
                Environment.status == "active",
                User.id == user_id,
                User.is_active.is_(True),
            )
        )
        grant = await session.scalar(
            select(Permission.id)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .join(UserRole, UserRole.role_id == RolePermission.role_id)
            .where(UserRole.user_id == user_id, Permission.permission_key == permission_key)
        )
        if owner is None or grant is None:
            raise EnvironmentAccessDenied
        return AuthorizedEnvironmentScope(environment_id, user_id, permission_key)
