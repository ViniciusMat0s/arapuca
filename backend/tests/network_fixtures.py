"""Real in-process SSH server for native Windows/Linux tests; no loopback override."""

import asyncio
import json
from contextlib import asynccontextmanager
from uuid import uuid4

import asyncssh
from pydantic import SecretStr

from app.engines.network.base import NetworkGrant
from app.engines.network.credential_store import SshCredentials
from app.engines.network.errors import ScopeDenied
from app.engines.network.models import NetworkScope
from app.services.lab_policy import TargetProfile
from tests.web_fixtures import local_private_ip

CONFIGURATION = dict(
    schema_version=1,
    password_authentication=False,
    keyboard_interactive_authentication=False,
    permit_root_login=False,
    public_key_authentication=True,
    public_key_required=True,
    forwarding_disabled=True,
    permit_tty=False,
    max_auth_tries=1,
    max_sessions=1,
)
EVENTS = dict(schema_version=1, accepted=1, rejected=0, opened=1, closed=0, scanned_bytes=256)


def scope():
    return NetworkScope(
        user_id=uuid4(), environment_id=uuid4(), target_id=uuid4(), campaign_id=uuid4()
    )


class FixedAccess:
    def __init__(self, grant):
        self.grant = grant
        self.allowed = True
        self.reservations = 0

    async def authorize(self, reference):
        if not self.allowed or reference != self.grant.scope:
            raise ScopeDenied
        return self.grant

    async def reserve(self, reference):
        grant = await self.authorize(reference)
        self.reservations += 1
        return grant


class MemorySecrets:
    def __init__(self, private_key, host_key):
        self.credentials = SshCredentials(
            SecretStr(private_key.export_private_key().decode()),
            SecretStr(host_key.export_public_key().decode().strip()),
        )
        self.loads = 0

    async def load(self, reference):
        assert reference == "synthetic-audit"
        self.loads += 1
        return self.credentials


@asynccontextmanager
async def controlled_ssh(*, response=None, stderr=b"", delay=0, accept=True):
    address = local_private_ip()
    host_key = asyncssh.generate_private_key("ssh-ed25519")
    client_key = asyncssh.generate_private_key("ssh-ed25519")
    state = dict(connections=0, public_key_checks=0, commands=[], active=0)
    started = asyncio.Event()

    class Server(asyncssh.SSHServer):
        def connection_made(self, connection):
            state["connections"] += 1

        def begin_auth(self, username):
            return True

        def public_key_auth_supported(self):
            return True

        def validate_public_key(self, username, key):
            state["public_key_checks"] += 1
            return (
                accept and username == "synthetic-auditor" and key == client_key.convert_to_public()
            )

    async def handle(process):
        state["commands"].append(process.command)
        state["active"] += 1
        started.set()
        try:
            if delay:
                await asyncio.sleep(delay)
            if response is not None:
                body = response
            elif process.command == "authlab-inspect-v1 configuration":
                body = json.dumps(CONFIGURATION).encode()
            elif process.command == "authlab-inspect-v1 events":
                body = json.dumps(EVENTS).encode()
            else:
                process.exit(126)
                return
            process.stdout.write(body)
            process.stderr.write(stderr)
            process.exit(0)
        except (OSError, asyncssh.Error):
            pass
        finally:
            state["active"] -= 1

    listener = await asyncssh.listen(
        address,
        0,
        server_factory=Server,
        server_host_keys=[host_key],
        process_factory=handle,
        encoding=None,
        password_auth=False,
        kbdint_auth=False,
        login_timeout=2,
    )
    reference = scope()
    profile = TargetProfile(
        host=address,
        protocol="ssh",
        port=listener.get_port(),
        addresses=(address,),
        networks=(f"{address}/32",),
        enabled=True,
        ssh_secret_id="synthetic-audit",
    )
    grant = NetworkGrant(
        scope=reference, profile=profile, timeout_seconds=0.5, max_response_bytes=4096
    )
    try:
        yield FixedAccess(grant), MemorySecrets(client_key, host_key), state, started
    finally:
        listener.close()
        await listener.wait_closed()
