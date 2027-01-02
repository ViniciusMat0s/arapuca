"""ID-only, GET-only HTTP observation with persisted quotas and DNS/peer pinning."""

import asyncio
import socket
import ssl
import time
from datetime import UTC, datetime, timedelta
from uuid import UUID

import h11
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.engines.web.event_collector import collect, persist
from app.engines.web.models import (
    PATHS,
    Failure,
    ObservationResult,
    Scenario,
    Scope,
    WebEvent,
)
from app.engines.web.response_parser import normalize
from app.engines.web.session_manager import SessionManager, SyntheticSession
from app.models import AuditLog, Campaign, Environment, TestEvent
from app.services.lab_policy import (
    LabDenied,
    LabPolicy,
    TargetProfile,
    private_address,
    resolve_profile,
)
from app.services.lab_targets import TargetResolver


class ObservationFailed(Exception):
    def __init__(self, reason: Failure) -> None:
        self.reason = reason
        super().__init__(reason.value)


async def _exchange(
    profile: TargetProfile,
    policy: LabPolicy,
    path: str,
    session: SyntheticSession,
) -> tuple[int, list[tuple[bytes, bytes]], bytes]:
    writer: asyncio.StreamWriter | None = None
    sock: socket.socket | None = None
    try:
        async with asyncio.timeout(policy.timeout_seconds):
            addresses = await resolve_profile(profile)
            address = addresses[0]
            sock = socket.socket(
                socket.AF_INET if address.version == 4 else socket.AF_INET6, socket.SOCK_STREAM
            )
            sock.setblocking(False)
            await asyncio.get_running_loop().sock_connect(sock, (str(address), profile.port))
            if private_address(str(sock.getpeername()[0])) != address:
                raise LabDenied
            tls = ssl.create_default_context() if profile.protocol == "https" else None
            reader, writer = await asyncio.open_connection(
                sock=sock,
                limit=16384,
                ssl=tls,
                server_hostname=profile.host if tls is not None else None,
            )
            sock = None
            peer = writer.get_extra_info("peername")
            if peer is None or private_address(str(peer[0])) != address:
                raise LabDenied
            session.require()
            host = profile.host if ":" not in profile.host else f"[{profile.host}]"
            headers = [
                (b"host", f"{host}:{profile.port}".encode("ascii")),
                (b"connection", b"close"),
                (b"accept-encoding", b"identity"),
            ]
            cookie = session.header(path, profile.protocol == "https")
            if cookie is not None:
                headers.append((b"cookie", cookie))
            connection = h11.Connection(h11.CLIENT, max_incomplete_event_size=16384)
            writer.write(
                connection.send(
                    h11.Request(method=b"GET", target=path.encode("ascii"), headers=headers)
                )
                or b""
            )
            writer.write(connection.send(h11.EndOfMessage()) or b"")
            await writer.drain()
            response: h11.Response | None = None
            body = bytearray()
            wire_bytes, event_count = 0, 0
            while True:
                event_count += 1
                if event_count > 4096:
                    raise ObservationFailed(Failure.TOO_LARGE)
                event = connection.next_event()
                if event is h11.NEED_DATA:
                    chunk = await reader.read(4096)
                    wire_bytes += len(chunk)
                    if wire_bytes > policy.max_response_bytes + 32768:
                        raise ObservationFailed(Failure.TOO_LARGE)
                    connection.receive_data(chunk)
                elif isinstance(event, h11.Response):
                    if not 200 <= event.status_code <= 599:
                        raise ObservationFailed(Failure.PROTOCOL)
                    response = event
                    response_headers = list(event.headers)
                    if sum(len(k) + len(v) + 4 for k, v in response_headers) > 16384:
                        raise ObservationFailed(Failure.TOO_LARGE)
                    if any(
                        k == b"content-encoding" and v.lower() != b"identity"
                        for k, v in response_headers
                    ):
                        raise ObservationFailed(Failure.PROTOCOL)
                    for key, value in response_headers:
                        if key == b"content-length" and int(value) > policy.max_response_bytes:
                            raise ObservationFailed(Failure.TOO_LARGE)
                    if 300 <= event.status_code <= 399:
                        return event.status_code, response_headers, b""
                elif isinstance(event, h11.Data):
                    body.extend(event.data)
                    if len(body) > policy.max_response_bytes:
                        raise ObservationFailed(Failure.TOO_LARGE)
                elif isinstance(event, h11.EndOfMessage):
                    if response is None or response.status_code < 200:
                        raise ObservationFailed(Failure.PROTOCOL)
                    return response.status_code, list(response.headers), bytes(body)
                elif isinstance(event, h11.InformationalResponse):
                    # No upgrades or interim chains are needed for these GET-only scenarios.
                    raise ObservationFailed(Failure.PROTOCOL)
                else:
                    raise ObservationFailed(Failure.PROTOCOL)
    except TimeoutError:
        raise ObservationFailed(Failure.TIMEOUT) from None
    except LabDenied:
        reason = (
            Failure.SESSION
            if session.revoked or time.monotonic() >= session.deadline
            else Failure.DESTINATION
        )
        raise ObservationFailed(reason) from None
    except (OSError, ValueError, h11.ProtocolError):
        raise ObservationFailed(Failure.PROTOCOL) from None
    finally:
        if writer is not None:
            writer.close()
            try:
                async with asyncio.timeout(0.2):
                    await writer.wait_closed()
            except (OSError, TimeoutError):
                pass
        if sock is not None:
            sock.close()


class WebEngine:
    def __init__(self, policy: LabPolicy, sessions: SessionManager | None = None) -> None:
        self.policy = policy
        self.sessions = sessions or SessionManager()
        self.resolver = TargetResolver(policy)

    async def authorize(self, db: AsyncSession, scope: Scope) -> TargetProfile:
        if not self.policy.web_enabled:
            raise LabDenied
        db.expire_all()
        profile = await self.resolver.authorize(db, **scope.model_dump())
        if profile.protocol not in {"http", "https"}:
            raise LabDenied
        return profile

    async def create_session(self, db: AsyncSession, scope: Scope) -> UUID:
        profile = await self.authorize(db, scope)
        return self.sessions.create(scope, profile).id

    async def reserve(self, db: AsyncSession, scope: Scope) -> TargetProfile:
        profile = await self.authorize(db, scope)
        # Environment update serializes all clients/campaigns/instances for this lab.
        if db.bind is None:
            raise LabDenied
        if db.bind.dialect.name == "sqlite":
            clock = await db.scalar(select(func.strftime("%Y-%m-%d %H:%M:%f", "now")))
            now = datetime.fromisoformat(str(clock)).replace(tzinfo=UTC)
        elif db.bind.dialect.name == "postgresql":
            clock = await db.scalar(select(func.current_timestamp()))
            if not isinstance(clock, datetime):
                raise LabDenied
            now = clock
        else:
            raise LabDenied
        environment = await db.scalar(
            update(Environment)
            .where(
                Environment.id == scope.environment_id,
                Environment.status == "active",
                Environment.web_request_count < self.policy.web_max_requests_per_environment,
                or_(Environment.web_next_at.is_(None), Environment.web_next_at <= now),
            )
            .values(
                web_request_count=Environment.web_request_count + 1,
                web_next_at=now + timedelta(seconds=self.policy.web_min_interval_seconds),
            )
            .returning(Environment.id)
        )
        campaign = await db.scalar(
            update(Campaign)
            .where(
                Campaign.id == scope.campaign_id,
                Campaign.created_by_id == scope.user_id,
                Campaign.target_id == scope.target_id,
                Campaign.status.in_(("queued", "running")),
                Campaign.lab_authorized.is_(True),
                Campaign.probe_count < self.policy.max_probes_per_campaign,
            )
            .values(probe_count=Campaign.probe_count + 1)
            .returning(Campaign.id)
        )
        if environment is None or campaign is None:
            await db.rollback()
            raise LabDenied
        db.add(
            AuditLog(
                actor_user_id=scope.user_id,
                resource_type="campaign",
                resource_id=str(scope.campaign_id),
                action="web_observation_reserved",
                outcome="allowed",
            )
        )
        await db.commit()
        revalidated = await self.authorize(db, scope)
        await db.rollback()  # No database transaction during network I/O.
        if revalidated != profile:
            raise LabDenied
        return profile

    async def observe(
        self,
        db: AsyncSession,
        scope: Scope,
        client_id: UUID,
        scenario: Scenario,
    ) -> ObservationResult:
        profile = await self.authorize(db, scope)
        session = self.sessions.get(client_id, scope, profile)
        if scenario not in profile.web_scenarios or session.lock.locked():
            raise LabDenied
        async with session.lock:
            response = None
            failure = None
            path = PATHS[scenario]
            attempted = False
            try:
                for hop in range(profile.web_redirect_limit + 1):
                    if hop:
                        await asyncio.sleep(self.policy.web_min_interval_seconds)
                    session.require()
                    if await self.reserve(db, scope) != profile:
                        raise LabDenied
                    attempted = True
                    status, headers, body = await _exchange(profile, self.policy, path, session)
                    session.require()
                    if await self.authorize(db, scope) != profile:
                        raise LabDenied
                    await db.rollback()
                    if 300 <= status <= 399:
                        locations = [v for k, v in headers if k == b"location"]
                        # Only exact predefined relative paths on this same approved origin.
                        allowed = {PATHS[s] for s in profile.web_scenarios}
                        if hop >= profile.web_redirect_limit or len(locations) != 1:
                            raise ObservationFailed(Failure.REDIRECT)
                        location = locations[0].decode("ascii", errors="replace")
                        if location not in allowed:
                            raise ObservationFailed(Failure.REDIRECT)
                        path = location
                        continue
                    session.receive(headers)
                    response = normalize(status, headers, body)
                    break
            except ObservationFailed as error:
                failure = error.reason
            except LabDenied:
                if not attempted:
                    raise
                failure = (
                    Failure.SESSION
                    if session.revoked or time.monotonic() >= session.deadline
                    else Failure.AUTHORIZATION
                )
            if response is None and failure is None:
                failure = Failure.REDIRECT
            event = collect(scope, client_id, scenario, response=response, failure=failure)
            rows = (
                await db.scalars(
                    select(TestEvent)
                    .where(
                        TestEvent.campaign_id == scope.campaign_id,
                        TestEvent.event_type == "authentication_policy_observed",
                    )
                    .order_by(TestEvent.created_at.desc())
                    .limit(100)
                )
            ).all()
            history = [WebEvent.model_validate(row.sanitized_metadata["event"]) for row in rows]
            history = sorted(
                (e for e in history if e.synthetic_client_id == client_id),
                key=lambda e: e.timestamp,
            )
            return await persist(db, event, tuple(history))

    async def aclose(self) -> None:
        self.sessions.close()
