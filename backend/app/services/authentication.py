"""Server-side administrative authentication, sessions, recovery and audit events."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol, cast
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.models import (
    AuditLog,
    AuthBootstrap,
    AuthSession,
    PasswordResetToken,
    Permission,
    RecoveryCode,
    Role,
    RolePermission,
    TotpCredential,
    User,
    UserRole,
)
from app.services.passwords import PasswordService
from app.services.rate_limit import RateLimiter
from app.services.totp import (
    decrypt_totp_secret,
    encrypt_totp_secret,
    generate_totp_secret,
    matching_totp_step,
)


class AuthenticationRejected(Exception):
    """An intentionally generic authentication or authorization failure."""


class AuthenticationRateLimited(Exception):
    """Authentication request exceeded the configured rate limit."""


class PasswordResetDeliveryUnavailable(Exception):
    """A user invitation could not be delivered by the configured mail transport."""


class PasswordResetDelivery(Protocol):
    async def send_reset(self, email: str, token: str) -> None: ...


@dataclass(frozen=True)
class SessionIssue:
    session_cookie: str
    csrf_token: str
    session: AuthSession


@dataclass(frozen=True)
class AuthenticatedIdentity:
    user_id: UUID
    email: str
    display_name: str
    role_keys: tuple[str, ...]
    session_id: UUID


def utcnow() -> datetime:
    return datetime.now(UTC)


def normalize_email(email: str) -> str:
    return email.strip().casefold()


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class AuthenticationService:
    def __init__(
        self,
        settings: Settings,
        limiter: RateLimiter,
        reset_delivery: PasswordResetDelivery | None = None,
    ) -> None:
        self.settings = settings
        self.limiter = limiter
        self.passwords = PasswordService(settings)
        self.reset_delivery = reset_delivery

    async def _audit(
        self,
        db: AsyncSession,
        *,
        action: str,
        outcome: str,
        actor_user_id: UUID | None = None,
        resource_id: str = "auth",
    ) -> None:
        db.add(
            AuditLog(
                actor_user_id=actor_user_id,
                resource_type="authentication",
                resource_id=resource_id,
                action=action,
                outcome=outcome,
            )
        )

    async def bootstrap_initial_admin(
        self,
        db: AsyncSession,
        *,
        email: str,
        display_name: str,
        password: str,
    ) -> tuple[str, list[str]]:
        """Atomically create the only bootstrap administrator and its initial MFA factor."""
        self.validate_password(password)
        normalized_email = normalize_email(email)
        if not normalized_email or len(normalized_email) > 320 or not display_name.strip():
            raise ValueError("Invalid administrator identity")
        if await db.get(AuthBootstrap, "initial-admin-v1") is not None:
            raise AuthenticationRejected
        existing_user = await db.scalar(select(User.id).limit(1))
        if existing_user is not None:
            raise AuthenticationRejected
        db.add(AuthBootstrap(key="initial-admin-v1"))
        await db.flush()

        permission_keys = {
            "users:manage": "Create and manage administrative roles",
            "environments:read": "Read owned lab environments",
            "environments:manage": "Manage owned lab environments",
            "campaigns:create": "Create authorized synthetic campaigns",
            "campaigns:run": "Run campaigns within approved lab scope",
            "campaigns:read": "Read campaign results",
            "findings:read": "Read findings and reports",
            "audit:read": "Read security audit events",
        }
        permission_rows = [
            Permission(permission_key=key, description=description)
            for key, description in permission_keys.items()
        ]
        role_rows = [
            Role(role_key=key, display_name=label)
            for key, label in (
                ("administrator", "Administrator"),
                ("researcher", "Researcher"),
                ("analyst", "Analyst"),
                ("auditor", "Auditor"),
            )
        ]
        db.add_all([*permission_rows, *role_rows])
        await db.flush()
        grants = {
            "administrator": set(permission_keys),
            "researcher": {
                "environments:read",
                "campaigns:create",
                "campaigns:run",
                "campaigns:read",
                "findings:read",
            },
            "analyst": {"campaigns:read", "findings:read"},
            "auditor": {"audit:read", "campaigns:read"},
        }
        permission_by_key = {row.permission_key: row for row in permission_rows}
        role_by_key = {row.role_key: row for row in role_rows}
        db.add_all(
            [
                RolePermission(
                    role_id=role_by_key[role_key].id,
                    permission_id=permission_by_key[permission_key].id,
                )
                for role_key, keys in grants.items()
                for permission_key in keys
            ]
        )
        user = User(
            email_normalized=normalized_email,
            display_name=display_name.strip(),
            password_hash=self.passwords.hash(password),
        )
        db.add(user)
        await db.flush()
        db.add(UserRole(user_id=user.id, role_id=role_by_key["administrator"].id))
        totp_secret = generate_totp_secret()
        db.add(
            TotpCredential(
                user_id=user.id,
                encrypted_secret=encrypt_totp_secret(self.settings, totp_secret),
                enabled=True,
            )
        )
        recovery_codes = [secrets.token_urlsafe(16) for _ in range(10)]
        db.add_all(
            [RecoveryCode(user_id=user.id, code_hash=digest(value)) for value in recovery_codes]
        )
        await self._audit(
            db,
            action="initial_administrator_bootstrapped",
            outcome="accepted",
            actor_user_id=user.id,
            resource_id=str(user.id),
        )
        await db.commit()
        return totp_secret, recovery_codes

    async def _rate_limit(
        self, namespace: str, identity: str, limit: int, window_seconds: int
    ) -> None:
        if not await self.limiter.allow(namespace, identity, limit, window_seconds):
            raise AuthenticationRateLimited

    async def issue_session(self, db: AsyncSession, user_id: UUID) -> SessionIssue:
        now = utcnow()
        raw_session = secrets.token_urlsafe(32)
        raw_csrf = secrets.token_urlsafe(32)
        auth_session = AuthSession(
            user_id=user_id,
            token_hash=digest(raw_session),
            csrf_hash=digest(raw_csrf),
            last_seen_at=now,
            expires_at=now + timedelta(seconds=self.settings.session_ttl_seconds),
        )
        db.add(auth_session)
        await db.flush()
        return SessionIssue(raw_session, raw_csrf, auth_session)

    async def login(
        self,
        db: AsyncSession,
        *,
        email: str,
        password: str,
        mfa_code: str | None,
        client_host: str,
        old_cookie: str | None = None,
    ) -> tuple[AuthenticatedIdentity, SessionIssue]:
        normalized_email = normalize_email(email)
        try:
            await self._rate_limit(
                "login-ip",
                client_host,
                self.settings.login_rate_limit_count,
                self.settings.login_rate_limit_window_seconds,
            )
            await self._rate_limit(
                "login-account",
                digest(normalized_email),
                self.settings.login_rate_limit_count,
                self.settings.login_rate_limit_window_seconds,
            )
        except AuthenticationRateLimited:
            await self._audit(
                db, action="login", outcome="rate_limited", resource_id=digest(normalized_email)
            )
            await db.commit()
            raise

        user = await db.scalar(select(User).where(User.email_normalized == normalized_email))
        encoded_hash = user.password_hash if user is not None else self.passwords.dummy_hash
        password_ok = self.passwords.verify(password, encoded_hash)
        if user is None or not user.is_active or not password_ok:
            await self._audit(
                db, action="login", outcome="denied", resource_id=digest(normalized_email)
            )
            await db.commit()
            raise AuthenticationRejected

        role_keys = tuple(
            await db.scalars(
                select(Role.role_key)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(UserRole.user_id == user.id)
            )
        )
        mfa = await db.get(TotpCredential, user.id)
        is_admin = "administrator" in role_keys
        if is_admin and (mfa is None or not mfa.enabled):
            await self._audit(
                db, action="mfa_login", outcome="admin_mfa_not_enrolled", actor_user_id=user.id
            )
            await db.commit()
            raise AuthenticationRejected
        if mfa is not None and mfa.enabled:
            accepted = await self._consume_mfa_code(db, user.id, mfa, mfa_code)
            if not accepted:
                await self._audit(db, action="mfa_login", outcome="denied", actor_user_id=user.id)
                await db.commit()
                raise AuthenticationRejected
            await self._audit(db, action="mfa_login", outcome="accepted", actor_user_id=user.id)

        if self.passwords.needs_rehash(user.password_hash):
            user.password_hash = self.passwords.hash(password)
        if old_cookie:
            await db.execute(
                update(AuthSession)
                .where(
                    AuthSession.token_hash == digest(old_cookie), AuthSession.revoked_at.is_(None)
                )
                .values(revoked_at=utcnow())
            )
        issue = await self.issue_session(db, user.id)
        identity = AuthenticatedIdentity(
            user_id=user.id,
            email=user.email_normalized,
            display_name=user.display_name,
            role_keys=role_keys,
            session_id=issue.session.id,
        )
        await self._audit(db, action="login", outcome="accepted", actor_user_id=user.id)
        await db.commit()
        return identity, issue

    async def _consume_mfa_code(
        self,
        db: AsyncSession,
        user_id: UUID,
        credential: TotpCredential,
        code: str | None,
    ) -> bool:
        if code is None:
            return False
        try:
            secret = decrypt_totp_secret(self.settings, credential.encrypted_secret)
        except Exception:
            return False
        step = matching_totp_step(secret, code)
        if step is not None:
            step_condition = (
                TotpCredential.last_accepted_step.is_(None)
                if credential.last_accepted_step is None
                else TotpCredential.last_accepted_step < step
            )
            result = cast(
                CursorResult[Any],
                await db.execute(
                    update(TotpCredential)
                    .where(
                        TotpCredential.user_id == user_id,
                        TotpCredential.enabled.is_(True),
                        step_condition,
                    )
                    .values(last_accepted_step=step)
                ),
            )
            if result.rowcount == 1:
                return True
        supplied_digest = digest(code)
        codes = await db.scalars(
            select(RecoveryCode).where(
                RecoveryCode.user_id == user_id, RecoveryCode.used_at.is_(None)
            )
        )
        for recovery in codes:
            if hmac.compare_digest(recovery.code_hash, supplied_digest):
                result = cast(
                    CursorResult[Any],
                    await db.execute(
                        update(RecoveryCode)
                        .where(RecoveryCode.id == recovery.id, RecoveryCode.used_at.is_(None))
                        .values(used_at=utcnow())
                    ),
                )
                return result.rowcount == 1
        return False

    async def authenticate_session(
        self, db: AsyncSession, raw_cookie: str | None, csrf_header: str | None, method: str
    ) -> AuthenticatedIdentity:
        if not raw_cookie:
            raise AuthenticationRejected
        auth_session = await db.scalar(
            select(AuthSession).where(AuthSession.token_hash == digest(raw_cookie))
        )
        now = utcnow()
        if auth_session is None or auth_session.revoked_at is not None:
            raise AuthenticationRejected
        expires_at = _aware(auth_session.expires_at)
        last_seen_at = _aware(auth_session.last_seen_at)
        if expires_at <= now or now - last_seen_at > timedelta(
            seconds=self.settings.session_idle_timeout_seconds
        ):
            auth_session.revoked_at = now
            await db.commit()
            raise AuthenticationRejected
        if method.upper() not in {"GET", "HEAD", "OPTIONS", "TRACE"}:
            if csrf_header is None or not hmac.compare_digest(
                auth_session.csrf_hash, digest(csrf_header)
            ):
                raise AuthenticationRejected
        user = await db.get(User, auth_session.user_id)
        if user is None or not user.is_active:
            raise AuthenticationRejected
        auth_session.last_seen_at = now
        role_keys = tuple(
            await db.scalars(
                select(Role.role_key)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(UserRole.user_id == user.id)
            )
        )
        await db.commit()
        return AuthenticatedIdentity(
            user_id=user.id,
            email=user.email_normalized,
            display_name=user.display_name,
            role_keys=role_keys,
            session_id=auth_session.id,
        )

    async def logout(self, db: AsyncSession, identity: AuthenticatedIdentity) -> None:
        await db.execute(
            update(AuthSession)
            .where(AuthSession.id == identity.session_id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=utcnow())
        )
        await self._audit(db, action="logout", outcome="accepted", actor_user_id=identity.user_id)
        await db.commit()

    async def rotate_csrf_token(self, db: AsyncSession, identity: AuthenticatedIdentity) -> str:
        raw_csrf = secrets.token_urlsafe(32)
        result = await db.execute(
            update(AuthSession)
            .where(
                AuthSession.id == identity.session_id,
                AuthSession.revoked_at.is_(None),
            )
            .values(csrf_hash=digest(raw_csrf))
            .returning(AuthSession.id)
        )
        if result.scalar_one_or_none() is None:
            await db.rollback()
            raise AuthenticationRejected
        await db.commit()
        return raw_csrf

    async def rotate_session(
        self, db: AsyncSession, identity: AuthenticatedIdentity
    ) -> SessionIssue:
        current = await db.get(AuthSession, identity.session_id)
        if current is not None and current.revoked_at is None:
            current.revoked_at = utcnow()
        issue = await self.issue_session(db, identity.user_id)
        await self._audit(
            db, action="session_rotated", outcome="accepted", actor_user_id=identity.user_id
        )
        return issue

    async def begin_mfa_enrollment(
        self, db: AsyncSession, identity: AuthenticatedIdentity
    ) -> tuple[str, str]:
        from app.services.totp import provisioning_uri

        existing = await db.get(TotpCredential, identity.user_id)
        if existing is not None and existing.enabled:
            raise AuthenticationRejected
        secret = generate_totp_secret()
        credential = TotpCredential(
            user_id=identity.user_id,
            encrypted_secret=encrypt_totp_secret(self.settings, secret),
            enabled=False,
        )
        if existing is None:
            db.add(credential)
        else:
            existing.encrypted_secret = credential.encrypted_secret
            existing.last_accepted_step = None
        await self._audit(
            db, action="mfa_enrollment_started", outcome="accepted", actor_user_id=identity.user_id
        )
        await db.commit()
        return secret, provisioning_uri(secret, identity.email)

    async def enable_mfa(
        self, db: AsyncSession, identity: AuthenticatedIdentity, code: str
    ) -> tuple[list[str], SessionIssue]:
        await self._rate_limit(
            "mfa-enrollment",
            str(identity.user_id),
            self.settings.login_rate_limit_count,
            self.settings.login_rate_limit_window_seconds,
        )
        credential = await db.scalar(
            select(TotpCredential)
            .where(TotpCredential.user_id == identity.user_id)
            .with_for_update()
        )
        if credential is None or credential.enabled:
            raise AuthenticationRejected
        try:
            secret = decrypt_totp_secret(self.settings, credential.encrypted_secret)
        except Exception:
            raise AuthenticationRejected from None
        step = matching_totp_step(secret, code)
        if step is None:
            await self._audit(
                db,
                action="mfa_enrollment_confirmed",
                outcome="denied",
                actor_user_id=identity.user_id,
            )
            await db.commit()
            raise AuthenticationRejected
        credential.enabled = True
        credential.last_accepted_step = step
        recovery_codes = [secrets.token_urlsafe(16) for _ in range(10)]
        db.add_all(
            [
                RecoveryCode(user_id=identity.user_id, code_hash=digest(code_value))
                for code_value in recovery_codes
            ]
        )
        issue = await self.rotate_session(db, identity)
        await self._audit(
            db,
            action="mfa_enrollment_confirmed",
            outcome="accepted",
            actor_user_id=identity.user_id,
        )
        await db.commit()
        return recovery_codes, issue

    async def disable_mfa(
        self, db: AsyncSession, identity: AuthenticatedIdentity, code: str
    ) -> SessionIssue:
        await self._rate_limit(
            "mfa-disable",
            str(identity.user_id),
            self.settings.login_rate_limit_count,
            self.settings.login_rate_limit_window_seconds,
        )
        if "administrator" in identity.role_keys:
            raise AuthenticationRejected
        credential = await db.get(TotpCredential, identity.user_id)
        if credential is None or not credential.enabled:
            raise AuthenticationRejected
        if not await self._consume_mfa_code(db, identity.user_id, credential, code):
            await self._audit(
                db, action="mfa_disabled", outcome="denied", actor_user_id=identity.user_id
            )
            await db.commit()
            raise AuthenticationRejected
        await db.execute(
            update(RecoveryCode)
            .where(RecoveryCode.user_id == identity.user_id)
            .values(used_at=utcnow())
        )
        await db.delete(credential)
        issue = await self.rotate_session(db, identity)
        await self._audit(
            db, action="mfa_disabled", outcome="accepted", actor_user_id=identity.user_id
        )
        await db.commit()
        return issue

    async def has_permission(
        self, db: AsyncSession, identity: AuthenticatedIdentity, permission_key: str
    ) -> bool:
        from app.models import Permission

        grant = await db.scalar(
            select(Permission.id)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .join(UserRole, UserRole.role_id == RolePermission.role_id)
            .where(
                UserRole.user_id == identity.user_id, Permission.permission_key == permission_key
            )
        )
        return grant is not None

    async def assign_roles(
        self,
        db: AsyncSession,
        actor: AuthenticatedIdentity,
        target_user_id: UUID,
        role_keys: list[str],
    ) -> tuple[tuple[str, ...], int, SessionIssue | None]:
        allowed_roles = {"administrator", "researcher", "analyst", "auditor"}
        if (
            not role_keys
            or len(set(role_keys)) != len(role_keys)
            or not set(role_keys) <= allowed_roles
        ):
            raise AuthenticationRejected
        target = await db.get(User, target_user_id)
        if target is None or not target.is_active:
            raise AuthenticationRejected
        if "administrator" in role_keys:
            mfa = await db.get(TotpCredential, target_user_id)
            if mfa is None or not mfa.enabled:
                raise AuthenticationRejected
        target_roles = list(await db.scalars(select(Role).where(Role.role_key.in_(role_keys))))
        if {role.role_key for role in target_roles} != set(role_keys):
            raise AuthenticationRejected
        current_role_keys = set(
            await db.scalars(
                select(Role.role_key)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(UserRole.user_id == target_user_id)
            )
        )
        if "administrator" in current_role_keys and "administrator" not in role_keys:
            second_admin = await db.scalar(
                select(User.id)
                .join(UserRole, UserRole.user_id == User.id)
                .join(Role, Role.id == UserRole.role_id)
                .where(
                    Role.role_key == "administrator",
                    User.is_active.is_(True),
                    User.id != target_user_id,
                )
                .limit(1)
            )
            if second_admin is None:
                raise AuthenticationRejected
        await db.execute(delete(UserRole).where(UserRole.user_id == target_user_id))
        db.add_all([UserRole(user_id=target_user_id, role_id=role.id) for role in target_roles])
        revoked = cast(
            CursorResult[Any],
            await db.execute(
                update(AuthSession)
                .where(AuthSession.user_id == target_user_id, AuthSession.revoked_at.is_(None))
                .values(revoked_at=utcnow())
            ),
        )
        replacement = (
            await self.issue_session(db, actor.user_id) if target_user_id == actor.user_id else None
        )
        await self._audit(
            db,
            action="roles_changed",
            outcome="accepted",
            actor_user_id=actor.user_id,
            resource_id=str(target_user_id),
        )
        await db.commit()
        return tuple(sorted(role_keys)), int(revoked.rowcount or 0), replacement

    async def invite_user(
        self,
        db: AsyncSession,
        actor: AuthenticatedIdentity,
        *,
        email: str,
        display_name: str,
        role_keys: list[str],
    ) -> UUID:
        allowed_roles = {"researcher", "analyst", "auditor"}
        normalized_email = normalize_email(email)
        if (
            not normalized_email
            or len(set(role_keys)) != len(role_keys)
            or not set(role_keys)
            or not set(role_keys) <= allowed_roles
            or self.reset_delivery is None
        ):
            raise PasswordResetDeliveryUnavailable
        existing = await db.scalar(select(User.id).where(User.email_normalized == normalized_email))
        if existing is not None:
            raise AuthenticationRejected
        roles = list(await db.scalars(select(Role).where(Role.role_key.in_(role_keys))))
        if {role.role_key for role in roles} != set(role_keys):
            raise AuthenticationRejected
        user = User(
            email_normalized=normalized_email,
            display_name=display_name.strip(),
            password_hash=self.passwords.hash(secrets.token_urlsafe(32)),
        )
        db.add(user)
        await db.flush()
        db.add_all([UserRole(user_id=user.id, role_id=role.id) for role in roles])
        raw_token = secrets.token_urlsafe(32)
        reset = PasswordResetToken(
            user_id=user.id,
            token_hash=digest(raw_token),
            expires_at=utcnow() + timedelta(minutes=20),
        )
        db.add(reset)
        await self._audit(
            db,
            action="user_invited",
            outcome="accepted",
            actor_user_id=actor.user_id,
            resource_id=str(user.id),
        )
        await db.commit()
        try:
            await self.reset_delivery.send_reset(user.email_normalized, raw_token)
        except Exception:
            await db.execute(
                update(PasswordResetToken)
                .where(PasswordResetToken.id == reset.id)
                .values(used_at=utcnow())
            )
            await self._audit(
                db,
                action="user_invitation_delivery",
                outcome="failed",
                actor_user_id=actor.user_id,
                resource_id=str(user.id),
            )
            await db.commit()
            raise PasswordResetDeliveryUnavailable from None
        return user.id

    async def begin_password_reset(
        self, db: AsyncSession, *, email: str, client_host: str
    ) -> tuple[str, str] | None:
        normalized_email = normalize_email(email)
        await self._rate_limit(
            "password-reset-ip",
            client_host,
            self.settings.recovery_rate_limit_count,
            self.settings.recovery_rate_limit_window_seconds,
        )
        await self._rate_limit(
            "password-reset-account",
            digest(normalized_email),
            self.settings.recovery_rate_limit_count,
            self.settings.recovery_rate_limit_window_seconds,
        )
        user = await db.scalar(select(User).where(User.email_normalized == normalized_email))
        raw_token: str | None = None
        if user is not None and user.is_active and self.reset_delivery is not None:
            raw_token = secrets.token_urlsafe(32)
            await db.execute(
                update(PasswordResetToken)
                .where(
                    PasswordResetToken.user_id == user.id,
                    PasswordResetToken.used_at.is_(None),
                )
                .values(used_at=utcnow())
            )
            db.add(
                PasswordResetToken(
                    user_id=user.id,
                    token_hash=digest(raw_token),
                    expires_at=utcnow() + timedelta(minutes=20),
                )
            )
            await db.flush()
        await self._audit(
            db,
            action="password_reset_requested",
            outcome="accepted" if self.reset_delivery is not None else "delivery_unconfigured",
            actor_user_id=user.id if user is not None else None,
            resource_id=digest(normalized_email),
        )
        await db.commit()
        if raw_token is None or user is None:
            return None
        return user.email_normalized, raw_token

    async def deliver_password_reset(
        self,
        factory: async_sessionmaker[AsyncSession],
        *,
        email: str,
        token: str,
    ) -> None:
        """Deliver after the generic HTTP response; invalidate/audit a failed delivery."""
        if self.reset_delivery is None:
            return
        try:
            await self.reset_delivery.send_reset(email, token)
        except Exception:
            async with factory() as db:
                await db.execute(
                    update(PasswordResetToken)
                    .where(PasswordResetToken.token_hash == digest(token))
                    .values(used_at=utcnow())
                )
                await self._audit(
                    db,
                    action="password_reset_requested",
                    outcome="delivery_failed",
                    resource_id=digest(normalize_email(email)),
                )
                await db.commit()

    async def complete_password_reset(
        self, db: AsyncSession, *, token: str, new_password: str, client_host: str
    ) -> None:
        await self._rate_limit(
            "password-reset-complete",
            client_host,
            self.settings.recovery_rate_limit_count,
            self.settings.recovery_rate_limit_window_seconds,
        )
        self.validate_password(new_password)
        reset = await db.scalar(
            select(PasswordResetToken)
            .where(PasswordResetToken.token_hash == digest(token))
            .with_for_update()
        )
        now = utcnow()
        if reset is None or reset.used_at is not None or _aware(reset.expires_at) <= now:
            await self._audit(db, action="password_reset_completed", outcome="denied")
            await db.commit()
            raise AuthenticationRejected
        user = await db.get(User, reset.user_id)
        if user is None or not user.is_active:
            await self._audit(db, action="password_reset_completed", outcome="denied")
            await db.commit()
            raise AuthenticationRejected
        user.password_hash = self.passwords.hash(new_password)
        reset.used_at = now
        await db.flush()
        await db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=now)
        )
        await db.execute(
            update(AuthSession)
            .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        await self._audit(
            db, action="password_reset_completed", outcome="accepted", actor_user_id=user.id
        )
        await db.commit()

    def validate_password(self, password: str) -> None:
        if len(password.encode("utf-8")) > 1024:
            raise ValueError("Password does not meet the configured length policy")
        self.passwords.validate_password(password)


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
