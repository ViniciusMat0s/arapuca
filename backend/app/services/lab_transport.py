"""Single bounded observation, pinned destination, verified peer, no redirects or credentials."""

import asyncio
import socket
import ssl
from dataclasses import dataclass

from app.services.lab_policy import (
    LabDenied,
    LabPolicy,
    TargetProfile,
    private_address,
    resolve_profile,
)


@dataclass(frozen=True)
class ProbeResult:
    protocol: str
    status: int | None
    received_bytes: int


async def observe(profile: TargetProfile, policy: LabPolicy) -> ProbeResult:
    writer: asyncio.StreamWriter | None = None
    sock: socket.socket | None = None
    try:
        async with asyncio.timeout(policy.timeout_seconds):
            addresses = await resolve_profile(profile)
            address = addresses[0]
            # Numeric sockaddr and explicit family: no second hostname resolution.
            family = socket.AF_INET if address.version == 4 else socket.AF_INET6
            sock = socket.socket(family, socket.SOCK_STREAM)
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
            sock = None  # StreamWriter now owns the socket.
            peer = writer.get_extra_info("peername")
            if peer is None or private_address(str(peer[0])) != address:
                raise LabDenied
            if profile.protocol == "ssh":
                banner = await reader.readuntil(b"\n")
                if len(banner) > 255 or not banner.startswith(b"SSH-2.0-"):
                    raise LabDenied
                return ProbeResult("ssh", None, len(banner))
            host = profile.host if ":" not in profile.host else f"[{profile.host}]"
            writer.write(
                (
                    f"GET / HTTP/1.1\r\nHost: {host}:{profile.port}\r\n"
                    "Connection: close\r\nAccept-Encoding: identity\r\n\r\n"
                ).encode("ascii")
            )
            await writer.drain()
            headers = await reader.readuntil(b"\r\n\r\n")
            first = headers.split(b"\r\n", 1)[0].split(b" ", 2)
            if len(first) < 2 or first[0] not in (b"HTTP/1.0", b"HTTP/1.1"):
                raise LabDenied
            status = int(first[1])
            # No setting enables redirects. Location is never followed or returned.
            if not 200 <= status <= 599 or 300 <= status <= 399:
                raise LabDenied
            size = 0
            while chunk := await reader.read(min(4096, policy.max_response_bytes + 1 - size)):
                size += len(chunk)
                if size > policy.max_response_bytes:
                    raise LabDenied
            return ProbeResult(profile.protocol, status, size)
    except (
        OSError,
        ValueError,
        TimeoutError,
        asyncio.IncompleteReadError,
        asyncio.LimitOverrunError,
    ):
        raise LabDenied from None
    finally:
        if writer is not None:
            writer.close()
        if sock is not None:
            sock.close()
