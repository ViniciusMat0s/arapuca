"""Negative SSRF/DNS/redirect controls; synthetic addresses, never probe external hosts."""

import asyncio
import ipaddress
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import ValidationError

from app.schemas.lab import TaskTargetReference
from app.services import lab_transport
from app.services.lab_policy import (
    LabDenied,
    LabPolicy,
    TargetProfile,
    load_policy,
    private_address,
    resolve_profile,
)


def profile(**changes):
    return TargetProfile.model_validate(
        dict(
            host="juice-shop",
            protocol="http",
            port=3000,
            addresses=["10.253.91.10"],
            networks=["10.253.91.0/24"],
            enabled=True,
        )
        | changes
    )


@pytest.mark.parametrize(
    "value",
    [
        "127.0.0.1",
        "::1",
        "0.0.0.0",
        "::",
        "169.254.169.254",
        "fe80::1",
        "8.8.8.8",
        "100.100.100.200",
        "192.0.0.192",
        "fd00:ec2::254",
        "fd20:ce::254",
        "::ffff:10.253.91.10",
        "2002:0afd:5b0a::1",
        "2130706433",
        "0x7f000001",
        "127.1",
        "0127.0.0.1",
        "fd12::1%eth0",
        "224.0.0.1",
        "ff02::1",
    ],
)
def test_forbidden_and_alternate_addresses(value):
    with pytest.raises(LabDenied):
        private_address(value)


@pytest.mark.parametrize(
    "changes",
    [
        dict(host="http://juice-shop"),
        dict(host="juice-shop/path"),
        dict(host="user@juice-shop"),
        dict(host="juice-shop\r\nInjected"),
        dict(protocol="ftp"),
        dict(port=0),
        dict(addresses=["10.254.91.10"]),
        dict(networks=["0.0.0.0/0"]),
        dict(addresses=["127.0.0.1"]),
        dict(host="10.253.91.11"),
    ],
)
def test_invalid_profiles_fail_closed(changes):
    with pytest.raises(ValidationError):
        profile(**changes)


def test_ipv6_ula_and_closed_allowlist():
    value = profile(
        host="fd12:3456:789a::10",
        addresses=["fd12:3456:789a::10"],
        networks=["fd12:3456:789a::/64"],
    )
    assert value.check_addresses({"fd12:3456:789a::10"}) == (
        ipaddress.ip_address("fd12:3456:789a::10"),
    )
    for answers in (set(), {"fd12:3456:789a::11"}, {"fd12:3456:789a::10", "::1"}):
        with pytest.raises(LabDenied):
            value.check_addresses(answers)


def test_policy_defaults_files_and_unknown_fields(tmp_path: Path):
    assert not load_policy(None).enabled
    with pytest.raises(LabDenied):
        LabPolicy().profile("juice-shop")
    with pytest.raises(ValidationError):
        LabPolicy.model_validate({"follow_redirects": True})
    with pytest.raises(ValidationError):
        LabPolicy.model_validate({"profiles": {"../invalid": profile().model_dump()}})
    path = tmp_path / "policy.json"
    path.write_text('{"enabled": false}', encoding="utf-8")
    assert not load_policy(path).enabled
    with pytest.raises(ValueError):
        load_policy(Path("relative.json"))
    with pytest.raises(ValidationError):
        TaskTargetReference.model_validate({"url": "http://example.invalid"})


@pytest.mark.asyncio
async def test_dns_rebinding_mixed_answers_and_resolution_changes(monkeypatch):
    lookup = AsyncMock(return_value=[(2, 1, 6, "", ("10.253.91.10", 3000))])
    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", lookup)
    value = profile()
    assert await resolve_profile(value) == (ipaddress.ip_address("10.253.91.10"),)
    for answers in (["127.0.0.1"], ["10.253.91.11"], ["10.253.91.10", "169.254.169.254"]):
        lookup.return_value = [(2, 1, 6, "", (v, 3000)) for v in answers]
        with pytest.raises(LabDenied):
            await resolve_profile(value)
    lookup.side_effect = OSError("private DNS failure")
    with pytest.raises(LabDenied):
        await resolve_profile(value)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "kind",
    [
        "ok",
        "ipv6",
        "tls",
        "redirect",
        "peer",
        "stream-peer",
        "oversize",
        "ssh",
        "bad-ssh",
        "bad-http",
        "timeout",
    ],
)
async def test_transport_pins_peer_bounds_response_and_never_follows_redirects(monkeypatch, kind):
    value = profile(protocol="https" if kind == "tls" else "ssh" if "ssh" in kind else "http")
    expected_ip = "10.253.91.10"
    if kind == "ipv6":
        expected_ip = "fd73:6175:7468:9::10"
        value = profile(
            host=expected_ip, addresses=[expected_ip], networks=["fd73:6175:7468:9::/64"]
        )
    sock = Mock()
    sock.getpeername.return_value = ("127.0.0.1" if kind == "peer" else expected_ip, 3000)
    writer = Mock()
    writer.get_extra_info.return_value = (
        "127.0.0.1" if kind == "stream-peer" else expected_ip,
        3000,
    )
    writer.drain = AsyncMock()
    reader = Mock()
    if "ssh" in kind:
        header = b"SSH-2.0-synthetic\r\n" if kind == "ssh" else b"Not SSH\r\n"
    else:
        header = (
            b"HTTP/1.1 302 Found\r\nLocation: http://169.254.169.254/\r\n\r\n"
            if kind == "redirect"
            else b"HTTP/1.1 200 OK\r\n\r\n"
        )
    if kind == "bad-http":
        header = b"INVALID\r\n\r\n"
    reader.readuntil = AsyncMock(return_value=header)
    reader.read = AsyncMock(side_effect=[b"X" * (65 if kind == "oversize" else 2), b""])
    connect = AsyncMock(side_effect=TimeoutError() if kind == "timeout" else None)
    opened = AsyncMock(return_value=(reader, writer))
    resolved = AsyncMock(return_value=(ipaddress.ip_address(expected_ip),))
    monkeypatch.setattr(lab_transport, "resolve_profile", resolved)
    monkeypatch.setattr(asyncio.get_running_loop(), "sock_connect", connect)
    monkeypatch.setattr(asyncio, "open_connection", opened)
    with monkeypatch.context() as patch:
        patch.setattr(lab_transport.socket, "socket", Mock(return_value=sock))
        if kind in {"ok", "ipv6", "tls", "ssh"}:
            result = await lab_transport.observe(value, LabPolicy(max_response_bytes=64))
            assert result.protocol == value.protocol
            assert result.status == (None if kind == "ssh" else 200)
        else:
            with pytest.raises(LabDenied):
                await lab_transport.observe(value, LabPolicy(max_response_bytes=64))
    assert connect.call_args.args[1] == (expected_ip, 3000)
    resolved.assert_awaited_once()
    assert opened.await_count <= 1
    if kind == "tls":
        assert opened.call_args.kwargs["ssl"].check_hostname
        assert opened.call_args.kwargs["server_hostname"] == "juice-shop"
    if kind == "ipv6":
        assert f"Host: [{expected_ip}]:3000".encode() in writer.write.call_args.args[0]
