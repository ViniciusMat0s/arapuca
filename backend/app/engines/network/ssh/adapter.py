"""Bounded key-only SSH inspection. No passwords, retries, shells, PTYs or forwarding."""

import asyncio
import json
import logging
import socket
from datetime import UTC, datetime
from uuid import uuid4

import asyncssh
import structlog
from pydantic import ValidationError

from app.engines.network.base import COMMANDS, NetworkAccess, NetworkAuditAdapter, NetworkGrant
from app.engines.network.credential_store import LabSecretStore
from app.engines.network.errors import (
    AuditTimeout,
    AuthenticationFailed,
    ErrorCode,
    HostKeyMismatch,
    InvalidEvidence,
    NetworkAuditError,
    ResponseLimitExceeded,
    ScopeDenied,
    SecretUnavailable,
)
from app.engines.network.models import (
    ConfigurationInspection,
    EnvironmentValidation,
    EvidenceContext,
    NetworkOperation,
    NetworkScope,
    SecurityEventBatch,
    SecurityEventCount,
    SecurityEventSnapshot,
    SecurityEventType,
    SshConfigurationSnapshot,
)
from app.engines.network.ssh.configuration_analyzer import analyze
from app.services.lab_policy import LabDenied, private_address, resolve_profile

# Transport DEBUG/INFO can contain usernames, addresses and remote payloads. Only
# the adapter's closed structured domain events may leave this library boundary.
_transport_log = logging.getLogger("asyncssh")
_transport_log.addHandler(logging.NullHandler())
_transport_log.propagate = False


class SshAuditAdapter(NetworkAuditAdapter):
    def __init__(self, scope: NetworkScope, access: NetworkAccess, secrets: LabSecretStore) -> None:
        self.scope = scope
        self.access = access
        self.secrets = secrets
        self.correlation_id = uuid4()
        self.client_id = uuid4()
        self._closed = False
        self._auth_failed = False
        self._busy = False
        self._connection: asyncssh.SSHClientConnection | None = None
        self._socket: socket.socket | None = None
        self._log = structlog.get_logger(__name__)

    def _require_open(self) -> None:
        if self._closed:
            raise NetworkAuditError(ErrorCode.CLOSED)
        if self._auth_failed:
            raise AuthenticationFailed
        if self._busy:
            raise NetworkAuditError(ErrorCode.BUSY)

    def _context(self) -> EvidenceContext:
        return EvidenceContext(
            correlation_id=self.correlation_id,
            environment_id=self.scope.environment_id,
            target_id=self.scope.target_id,
            campaign_id=self.scope.campaign_id,
            synthetic_client_id=self.client_id,
            timestamp=datetime.now(UTC),
        )

    async def _authorize(self) -> NetworkGrant:
        grant = await self.access.authorize(self.scope)
        if self._closed:
            raise NetworkAuditError(ErrorCode.CLOSED)
        if (
            grant.scope != self.scope
            or grant.profile.protocol != "ssh"
            or not grant.profile.enabled
            or grant.profile.ssh_secret_id is None
        ):
            raise ScopeDenied
        return grant

    async def _keys(self, grant: NetworkGrant) -> tuple[asyncssh.SSHKey, asyncssh.SSHKey]:
        reference = grant.profile.ssh_secret_id
        if reference is None:
            raise SecretUnavailable
        credentials = await self.secrets.load(reference)
        if credentials.username != "synthetic-auditor":
            raise SecretUnavailable
        try:
            key = asyncssh.import_private_key(credentials.private_key.get_secret_value())
            public = credentials.host_public_key.get_secret_value()
            if len(public.splitlines()) != 1:
                raise ValueError
            pin = asyncssh.import_public_key(public)
            if key.get_algorithm() != "ssh-ed25519" or pin.get_algorithm() != "ssh-ed25519":
                raise ValueError
            return key, pin
        except (ValueError, asyncssh.KeyImportError):
            raise SecretUnavailable from None

    async def validate_environment(self) -> EnvironmentValidation:
        self._require_open()
        self._busy = True
        try:
            async with asyncio.timeout(5):
                grant = await self._authorize()
                await self._keys(grant)
            result = EnvironmentValidation(context=self._context())
            self._record(NetworkOperation.VALIDATE, "allowed")
            return result
        except TimeoutError:
            self._record(NetworkOperation.VALIDATE, ErrorCode.TIMEOUT.value)
            raise AuditTimeout from None
        except NetworkAuditError as error:
            self._record(NetworkOperation.VALIDATE, error.code.value)
            raise
        finally:
            self._busy = False

    def _record(self, operation: NetworkOperation, outcome: str) -> None:
        self._log.info(
            "network_audit_operation",
            operation=operation.value,
            outcome=outcome,
            campaign_id=str(self.scope.campaign_id),
            environment_id=str(self.scope.environment_id),
            target_id=str(self.scope.target_id),
            synthetic_client_id=str(self.client_id),
            correlation_id=str(self.correlation_id),
        )

    async def _disconnect(self) -> None:
        connection, self._connection = self._connection, None
        sock, self._socket = self._socket, None
        if connection is not None:
            connection.close()
            try:
                async with asyncio.timeout(0.25):
                    await connection.wait_closed()
            except (OSError, TimeoutError, asyncssh.Error):
                connection.abort()
        if sock is not None:
            sock.close()

    async def _read_process(
        self, connection: asyncssh.SSHClientConnection, operation: NetworkOperation, maximum: int
    ) -> bytes:
        process = await connection.create_process(
            COMMANDS[operation],
            encoding=None,
            request_pty=False,
            env={},
            send_env=[],
            window=16384,
            max_pktsize=4096,
        )
        size = 0

        async def read(stream: asyncssh.SSHReader[bytes]) -> bytes:
            nonlocal size
            body = bytearray()
            while True:
                if size > maximum:
                    raise ResponseLimitExceeded
                chunk = await stream.read(min(2048, maximum + 1 - size))
                if not chunk:
                    break
                size += len(chunk)
                if size > maximum:
                    raise ResponseLimitExceeded
                body.extend(chunk)
            return bytes(body)

        tasks = [
            asyncio.create_task(read(process.stdout)),
            asyncio.create_task(read(process.stderr)),
        ]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_EXCEPTION)
            for task in done:
                task.result()
            stdout, stderr = await asyncio.gather(*tasks)
            await process.wait_closed()
            if process.exit_status != 0 or stderr:
                raise InvalidEvidence
            return stdout
        finally:
            process.close()
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _observe(
        self,
        operation: NetworkOperation,
    ) -> ConfigurationInspection | SecurityEventBatch:
        self._require_open()
        self._busy = True
        try:
            # Includes backend authorization/secret loading, then one bounded connection.
            async with asyncio.timeout(5):
                grant = await self._authorize()
                key, pin = await self._keys(grant)
                if await self.access.reserve(self.scope) != grant:
                    raise ScopeDenied
                if await self._authorize() != grant:
                    raise ScopeDenied
                async with asyncio.timeout(grant.timeout_seconds):
                    addresses = await resolve_profile(grant.profile)
                    if self._closed:
                        raise NetworkAuditError(ErrorCode.CLOSED)
                    address = addresses[0]
                    self._socket = socket.socket(
                        socket.AF_INET if address.version == 4 else socket.AF_INET6,
                        socket.SOCK_STREAM,
                    )
                    self._socket.setblocking(False)
                    await asyncio.get_running_loop().sock_connect(
                        self._socket, (str(address), grant.profile.port)
                    )
                    peer = self._socket.getpeername()
                    if private_address(str(peer[0])) != address or peer[1] != grant.profile.port:
                        raise ScopeDenied
                    connection = await asyncssh.connect(
                        grant.profile.host,
                        grant.profile.port,
                        sock=self._socket,
                        config=None,
                        username="synthetic-auditor",
                        client_keys=[key],
                        known_hosts=([pin], [], []),
                        agent_path=None,
                        disable_trivial_auth=True,
                        agent_forwarding=False,
                        preferred_auth=["publickey"],
                        password_auth=False,
                        kbdint_auth=False,
                        host_based_auth=False,
                        gss_auth=False,
                        gss_kex=False,
                        compression_algs=["none"],
                        connect_timeout=grant.timeout_seconds,
                        login_timeout=grant.timeout_seconds,
                    )
                    self._connection = connection
                    self._socket = None  # AsyncSSH owns the connected socket now.
                    peer = connection.get_extra_info("peername")
                    if (
                        peer is None
                        or private_address(str(peer[0])) != address
                        or peer[1] != grant.profile.port
                    ):
                        raise ScopeDenied
                    if await self._authorize() != grant:
                        raise ScopeDenied
                    raw = await self._read_process(connection, operation, grant.max_response_bytes)
                    if await self._authorize() != grant:
                        raise ScopeDenied
                    # Parse only inside the deadline; retain neither raw output nor exceptions.
                    data = json.loads(raw)
                    if operation == NetworkOperation.CONFIGURATION:
                        snapshot = SshConfigurationSnapshot.model_validate(data)
                        result: ConfigurationInspection | SecurityEventBatch = (
                            ConfigurationInspection(
                                context=self._context(),
                                configuration=snapshot,
                                checks=analyze(snapshot),
                            )
                        )
                    else:
                        events = SecurityEventSnapshot.model_validate(data)
                        result = SecurityEventBatch(
                            context=self._context(),
                            scanned_bytes=events.scanned_bytes,
                            events=tuple(
                                SecurityEventCount(event_type=kind, count=count)
                                for kind, count in (
                                    (SecurityEventType.AUTH_ACCEPTED, events.accepted),
                                    (SecurityEventType.AUTH_REJECTED, events.rejected),
                                    (SecurityEventType.SESSION_OPENED, events.opened),
                                    (SecurityEventType.SESSION_CLOSED, events.closed),
                                )
                            ),
                        )
            self._record(operation, "allowed")
            return result
        except asyncssh.HostKeyNotVerifiable:
            self._record(operation, ErrorCode.HOST_KEY_MISMATCH.value)
            raise HostKeyMismatch from None
        except asyncssh.PermissionDenied:
            self._auth_failed = True
            self._record(operation, ErrorCode.AUTHENTICATION_FAILED.value)
            raise AuthenticationFailed from None
        except TimeoutError:
            self._record(operation, ErrorCode.TIMEOUT.value)
            raise AuditTimeout from None
        except (ValidationError, ValueError, UnicodeError, RecursionError):
            self._record(operation, ErrorCode.INVALID_EVIDENCE.value)
            raise InvalidEvidence from None
        except LabDenied:
            self._record(operation, ErrorCode.SCOPE_DENIED.value)
            raise ScopeDenied from None
        except NetworkAuditError as error:
            self._record(operation, error.code.value)
            raise
        except (OSError, asyncssh.Error):
            self._record(operation, ErrorCode.CONNECTION_FAILED.value)
            raise NetworkAuditError(ErrorCode.CONNECTION_FAILED) from None
        finally:
            await self._disconnect()
            self._busy = False

    async def inspect_configuration(self) -> ConfigurationInspection:
        result = await self._observe(NetworkOperation.CONFIGURATION)
        if not isinstance(result, ConfigurationInspection):
            raise InvalidEvidence
        return result

    async def collect_security_events(self) -> SecurityEventBatch:
        result = await self._observe(NetworkOperation.EVENTS)
        if not isinstance(result, SecurityEventBatch):
            raise InvalidEvidence
        return result

    async def close(self) -> None:
        self._closed = True
        await self._disconnect()
