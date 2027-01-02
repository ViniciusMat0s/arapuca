"""Real self-addressed private HTTP server; no production loopback exception."""

import asyncio
import contextlib
import socket
from contextlib import asynccontextmanager

from app.engines.web.models import PATHS, Scenario
from app.services.lab_policy import LabDenied, LabPolicy, TargetProfile, private_address


def local_private_ip():
    for record in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
        address = record[4][0]
        try:
            private_address(address)
            return address
        except LabDenied:
            continue
    raise RuntimeError("A private local interface is required for real HTTP integration")


@asynccontextmanager
async def controlled_server(*, redirect=b"/__authlab__/control", raw=None, delay=0):
    address = local_private_ip()
    requests = []
    tasks = set()

    async def handle(reader, writer):
        task = asyncio.current_task()
        tasks.add(task)
        try:
            # Never accept a remote client; these responses are synthetic test material.
            if writer.get_extra_info("peername")[0] != address:
                return
            request = await reader.readuntil(b"\r\n\r\n")
            requests.append(request)
            path = request.split(b" ")[1]
            if delay or path == b"/__authlab__/slow":
                await asyncio.sleep(delay or 0.3)
            if raw is not None:
                writer.write(raw)
            else:
                status, extra = b"200 OK", b""
                body = b'{"authenticated":false}'
                if path == b"/__authlab__/limited":
                    status = b"429 Too Many Requests"
                    extra = b"Retry-After: 2\r\nRateLimit-Remaining: 0\r\n"
                    body = b'{"authenticated":false,"protection_active":true}'
                elif path == b"/__authlab__/large":
                    body = b"x" * 70000
                elif path == b"/__authlab__/redirect":
                    status, extra = b"302 Found", b"Location: " + redirect + b"\r\n"
                elif path == b"/__authlab__/sensitive":
                    extra = (
                        b"Set-Cookie: synthetic=fixture-private; Path=/; Max-Age=30\r\n"
                        b"Authorization: Bearer fixture-private\r\n"
                        b"X-PII: fixture-person@example.invalid\r\n"
                    )
                    body = (
                        b'{"password":"fixture-private","token":"fixture-private",'
                        b'"email":"fixture-person@example.invalid","authenticated":false}'
                    )
                writer.write(
                    b"HTTP/1.1 "
                    + status
                    + b"\r\nContent-Type: application/json\r\n"
                    + extra
                    + b"Content-Length: "
                    + str(len(body)).encode()
                    + b"\r\nConnection: close\r\n\r\n"
                    + body
                )
            await writer.drain()
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            writer.close()
            with contextlib.suppress(ConnectionError):
                await writer.wait_closed()
            tasks.discard(task)

    server = await asyncio.start_server(handle, address, 0)
    port = server.sockets[0].getsockname()[1]
    profile = TargetProfile(
        host=address,
        port=port,
        protocol="http",
        enabled=True,
        addresses=(address,),
        networks=(f"{address}/32",),
        web_scenarios=tuple(Scenario),
    )
    policy = LabPolicy(
        enabled=True,
        web_enabled=True,
        timeout_seconds=0.1,
        max_response_bytes=1024,
        profiles={"controlled": profile},
    )
    try:
        yield profile, policy, requests
    finally:
        server.close()
        await server.wait_closed()
        pending = list(tasks)
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)


def path(scenario):
    return PATHS[scenario]
