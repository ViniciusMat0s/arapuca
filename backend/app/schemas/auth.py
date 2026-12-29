"""Request/response shapes for administrative authentication and RBAC."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

RoleKey = Literal["administrator", "researcher", "analyst", "auditor"]


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)
    mfa_code: str | None = Field(default=None, min_length=6, max_length=64)


class PasswordResetRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)


class PasswordResetCompletion(BaseModel):
    token: str = Field(min_length=32, max_length=128)
    new_password: str = Field(min_length=12, max_length=1024)


class MfaCodeRequest(BaseModel):
    code: str = Field(min_length=6, max_length=64)


class SessionUser(BaseModel):
    id: UUID
    email: str
    display_name: str
    roles: tuple[str, ...]


class AuthenticatedResponse(BaseModel):
    user: SessionUser
    csrf_token: str


class CsrfTokenResponse(BaseModel):
    csrf_token: str


class MfaEnrollmentResponse(BaseModel):
    secret: str
    provisioning_uri: str


class MfaEnabledResponse(BaseModel):
    recovery_codes: list[str]
    csrf_token: str


class RoleAssignmentRequest(BaseModel):
    roles: list[RoleKey] = Field(min_length=1, max_length=4)

    @field_validator("roles")
    @classmethod
    def unique_roles(cls, roles: list[RoleKey]) -> list[RoleKey]:
        if len(set(roles)) != len(roles):
            raise ValueError("roles must be unique")
        return roles


class UserInvitationRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    display_name: str = Field(min_length=1, max_length=120)
    roles: list[Literal["researcher", "analyst", "auditor"]] = Field(min_length=1, max_length=3)

    @field_validator("email")
    @classmethod
    def validate_email_shape(cls, email: str) -> str:
        value = email.strip()
        local, separator, domain = value.rpartition("@")
        if (
            not separator
            or not local
            or "." not in domain
            or any(character.isspace() for character in value)
        ):
            raise ValueError("email address is invalid")
        return value

    @field_validator("roles")
    @classmethod
    def unique_invitation_roles(
        cls, roles: list[Literal["researcher", "analyst", "auditor"]]
    ) -> list[Literal["researcher", "analyst", "auditor"]]:
        if len(set(roles)) != len(roles):
            raise ValueError("roles must be unique")
        return roles


class RoleAssignmentResponse(BaseModel):
    user_id: UUID
    roles: list[RoleKey]
    revoked_sessions: int
    csrf_token: str | None = None


class UserInvitationResponse(BaseModel):
    user_id: UUID
    roles: list[Literal["researcher", "analyst", "auditor"]]


class EnvironmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    status: str
