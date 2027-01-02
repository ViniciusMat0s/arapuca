"""Explicit built-ins only. No imports, entry points or plugin paths from requests."""

from app.engines.network.base import NetworkAccess, NetworkAuditAdapter
from app.engines.network.credential_store import LabSecretStore
from app.engines.network.errors import ErrorCode, NetworkAuditError
from app.engines.network.models import NetworkScope
from app.engines.network.ssh.adapter import SshAuditAdapter


def create_adapter(
    protocol: str,
    scope: NetworkScope,
    access: NetworkAccess,
    secrets: LabSecretStore,
) -> NetworkAuditAdapter:
    if protocol != "ssh":
        raise NetworkAuditError(ErrorCode.INVALID_CONFIGURATION)
    return SshAuditAdapter(scope, access, secrets)
