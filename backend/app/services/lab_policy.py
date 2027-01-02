"""Operator-controlled closed allowlist; no user-supplied network destinations."""

import asyncio
import ipaddress
import re
import socket
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engines.web.models import Scenario

Address = ipaddress.IPv4Address | ipaddress.IPv6Address
Network = ipaddress.IPv4Network | ipaddress.IPv6Network
PRIVATE = tuple(
    ipaddress.ip_network(v) for v in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")
)


class LabDenied(Exception):
    """Generic denial; do not expose hosts, addresses, or DNS/connection errors."""


def private_network(net: Network) -> bool:
    for allowed in PRIVATE:
        if isinstance(net, ipaddress.IPv4Network) and isinstance(allowed, ipaddress.IPv4Network):
            if net.subnet_of(allowed):
                return True
        elif isinstance(net, ipaddress.IPv6Network) and isinstance(allowed, ipaddress.IPv6Network):
            if net.subnet_of(allowed):
                return True
    return False


def private_address(value: str) -> Address:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        raise LabDenied from None
    if "%" in value or not any(address in net for net in PRIVATE if net.version == address.version):
        raise LabDenied
    if address in {ipaddress.ip_address("fd00:ec2::254"), ipaddress.ip_address("fd20:ce::254")}:
        raise LabDenied
    if isinstance(address, ipaddress.IPv6Address) and (
        address.ipv4_mapped or address.sixtofour or address.teredo
    ):
        raise LabDenied
    return address


class TargetProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    host: str = Field(min_length=1, max_length=253)
    protocol: Literal["http", "https", "ssh"]
    port: int = Field(ge=1, le=65535)
    addresses: tuple[str, ...] = Field(min_length=1, max_length=8)
    networks: tuple[str, ...] = Field(min_length=1, max_length=8)
    enabled: bool = False

    web_scenarios: tuple[Scenario, ...] = (Scenario.LANDING, Scenario.SESSION)
    web_redirect_limit: int = Field(default=0, ge=0, le=2)
    ssh_secret_id: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9-]{0,63}$")

    @model_validator(mode="after")
    def validate_destination(self) -> "TargetProfile":
        try:
            literal = ipaddress.ip_address(self.host)
        except ValueError:
            literal = None
        if literal is None and not re.fullmatch(r"[a-z][a-z0-9]*(?:[-.][a-z0-9]+)*", self.host):
            raise ValueError("Invalid lab hostname")
        try:
            nets = tuple(ipaddress.ip_network(v, strict=True) for v in self.networks)
            if any(not private_network(net) for net in nets):
                raise LabDenied
            for value in self.addresses:
                address = private_address(value)
                if not any(address.version == net.version and address in net for net in nets):
                    raise LabDenied
                if literal is not None and literal != address:
                    raise LabDenied
        except (ValueError, LabDenied):
            raise ValueError("Lab addresses must belong to approved private networks") from None
        return self

    def check_addresses(self, values: set[str]) -> tuple[Address, ...]:
        addresses = {private_address(v) for v in values}
        expected = {private_address(v) for v in self.addresses}
        if not addresses or addresses != expected:
            raise LabDenied
        return tuple(sorted(addresses, key=str))


class LabPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    enabled: bool = False
    max_probes_per_campaign: int = Field(default=20, ge=1, le=100)
    timeout_seconds: float = Field(default=3, ge=0.1, le=5)
    max_response_bytes: int = Field(default=4096, ge=64, le=65536)
    web_enabled: bool = False
    web_max_requests_per_environment: int = Field(default=100, ge=1, le=100)
    web_min_interval_seconds: float = Field(default=1, ge=1, le=5)
    network_enabled: bool = False
    network_min_interval_seconds: float = Field(default=1, ge=1, le=5)
    network_max_requests_per_environment: int = Field(default=100, ge=1, le=100)
    profiles: dict[str, TargetProfile] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_keys(self) -> "LabPolicy":
        if len(self.profiles) > 32 or any(
            not re.fullmatch(r"[a-z][a-z0-9-]{0,63}", key) for key in self.profiles
        ):
            raise ValueError("Invalid lab profile keys")
        return self

    def profile(self, key: str) -> TargetProfile:
        profile = self.profiles.get(key)
        if not self.enabled or profile is None or not profile.enabled:
            raise LabDenied
        return profile


def load_policy(path: Path | None) -> LabPolicy:
    if path is None:
        return LabPolicy()
    if not path.is_absolute() or path.stat().st_size > 65536:
        raise ValueError("Invalid lab policy file")
    return LabPolicy.model_validate_json(path.read_text(encoding="utf-8"))


async def resolve_profile(profile: TargetProfile) -> tuple[Address, ...]:
    try:
        records = await asyncio.get_running_loop().getaddrinfo(
            profile.host, profile.port, type=socket.SOCK_STREAM
        )
        return profile.check_addresses({str(record[4][0]) for record in records})
    except (OSError, ValueError):
        raise LabDenied from None
