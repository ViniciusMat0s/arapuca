"""Process-local, host-only synthetic cookie jars. No credential input or persistence."""

import asyncio
import re
import time
from dataclasses import dataclass, field
from http.cookies import CookieError, SimpleCookie
from uuid import UUID, uuid4

from pydantic import SecretStr

from app.engines.web.models import Scope
from app.services.lab_policy import LabDenied, TargetProfile


@dataclass(repr=False)
class Cookie:
    value: SecretStr
    path: str
    secure: bool
    expires: float


@dataclass(repr=False)
class SyntheticSession:
    id: UUID
    scope: Scope
    origin: tuple[str, str, int]
    deadline: float
    revoked: bool = False
    cookies: dict[str, Cookie] = field(default_factory=dict)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def require(self) -> None:
        if self.revoked or time.monotonic() >= self.deadline:
            self.cookies.clear()
            raise LabDenied

    def header(self, path: str, https: bool) -> bytes | None:
        self.require()
        now = time.monotonic()
        self.cookies = {key: value for key, value in self.cookies.items() if value.expires > now}
        values = [
            f"{key}={cookie.value.get_secret_value()}"
            for key, cookie in sorted(self.cookies.items())
            if (not cookie.secure or https)
            and (path == cookie.path or path.startswith(cookie.path.rstrip("/") + "/"))
        ]
        return "; ".join(values).encode("ascii") if values else None

    def receive(self, headers: list[tuple[bytes, bytes]]) -> None:
        self.require()
        for name, value in headers:
            if name.lower() != b"set-cookie" or len(value) > 1024:
                continue
            try:
                text = value.decode("ascii")
                if any(ord(char) < 32 or ord(char) > 126 for char in text):
                    continue
                jar = SimpleCookie()
                jar.load(text)
                for key, morsel in jar.items():
                    if morsel["domain"] or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", key):
                        continue
                    path = morsel["path"] or "/"
                    if not re.fullmatch(r"/[a-zA-Z0-9/_-]{0,127}", path):
                        continue
                    ttl = morsel["max-age"]
                    if ttl and (not re.fullmatch(r"-?[0-9]{1,6}", ttl) or int(ttl) <= 0):
                        self.cookies.pop(key, None)
                        continue
                    # Expires-only cookies are conservatively ignored; never extend session TTL.
                    if morsel["expires"] and not ttl:
                        self.cookies.pop(key, None)
                        continue
                    if not re.fullmatch(r"[a-zA-Z0-9_.~-]{1,512}", morsel.value):
                        continue
                    if len(self.cookies) < 8 or key in self.cookies:
                        self.cookies[key] = Cookie(
                            SecretStr(morsel.value),
                            path,
                            bool(morsel["secure"]),
                            min(self.deadline, time.monotonic() + (int(ttl) if ttl else 60)),
                        )
            except (UnicodeError, CookieError, ValueError):
                continue


class SessionManager:
    def __init__(self, ttl_seconds: float = 60, max_sessions: int = 128) -> None:
        if not 0 < ttl_seconds <= 300 or not 1 <= max_sessions <= 128:
            raise ValueError("Invalid synthetic session limits")
        self.ttl = ttl_seconds
        self.capacity = max_sessions
        self._sessions: dict[UUID, SyntheticSession] = {}

    def create(self, scope: Scope, profile: TargetProfile) -> SyntheticSession:
        self._sessions = {
            key: value
            for key, value in self._sessions.items()
            if not value.revoked and value.deadline > time.monotonic()
        }
        if len(self._sessions) >= self.capacity or profile.protocol not in {"http", "https"}:
            raise LabDenied
        session = SyntheticSession(
            uuid4(),
            scope,
            (profile.protocol, profile.host, profile.port),
            time.monotonic() + self.ttl,
        )
        self._sessions[session.id] = session
        return session

    def get(self, client_id: UUID, scope: Scope, profile: TargetProfile) -> SyntheticSession:
        session = self._sessions.get(client_id)
        if (
            session is None
            or session.scope != scope
            or session.origin != (profile.protocol, profile.host, profile.port)
        ):
            raise LabDenied
        session.require()
        return session

    def revoke(self, client_id: UUID, scope: Scope) -> None:
        session = self._sessions.get(client_id)
        if session is None or session.scope != scope:
            raise LabDenied
        session.revoked = True
        session.cookies.clear()

    def close(self) -> None:
        for session in self._sessions.values():
            session.revoked = True
            session.cookies.clear()
        self._sessions.clear()
