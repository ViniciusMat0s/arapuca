"""Mounted credential-store implementation; reference IDs come only from operator profiles."""

import json
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from pydantic import SecretStr

from app.engines.network.errors import SecretUnavailable


@dataclass(frozen=True, repr=False)
class SshCredentials:
    private_key: SecretStr
    host_public_key: SecretStr
    username: str = "synthetic-auditor"


class LabSecretStore(Protocol):
    async def load(self, reference: str) -> SshCredentials:
        """Return one synthetic account key and its independently provisioned host pin.

        Never fetch host keys from the network, use a local SSH agent, or return a
        password. Implementations must bound reads and hide values in errors/logs.
        """
        ...


class MountedLabSecretStore:
    def __init__(self, directory: Path | None) -> None:
        self.directory = directory

    async def load(self, reference: str) -> SshCredentials:
        if (
            self.directory is None
            or not self.directory.is_absolute()
            or not re.fullmatch(r"[a-z][a-z0-9-]{0,63}", reference)
        ):
            raise SecretUnavailable
        path = self.directory / (reference + ".json")
        try:
            if self.directory.is_symlink() or path.is_symlink():
                raise SecretUnavailable
            if path.resolve().parent != self.directory.resolve():
                raise SecretUnavailable
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
            descriptor = os.open(path, flags)
            with os.fdopen(descriptor, "rb") as source:
                info = os.fstat(source.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_size > 16384:
                    raise SecretUnavailable
                if os.name != "nt" and info.st_mode & 0o077:
                    raise SecretUnavailable
                raw = source.read(16385)
            if len(raw) > 16384:
                raise SecretUnavailable
            data = json.loads(raw)
            if not isinstance(data, dict) or set(data) != {"private_key", "host_public_key"}:
                raise SecretUnavailable
            if any(not isinstance(data[k], str) or not 1 <= len(data[k]) <= 8192 for k in data):
                raise SecretUnavailable
            return SshCredentials(
                SecretStr(data["private_key"]), SecretStr(data["host_public_key"])
            )
        except (OSError, ValueError, UnicodeError):
            raise SecretUnavailable from None
