"""Validate only the dedicated network inspection lab; never print env or raw logs."""

import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory


def docker(*arguments: str, source: str | None = None) -> str:
    result = subprocess.run(
        ["docker", *arguments], input=source, text=True, capture_output=True, check=False
    )
    if result.returncode:
        raise RuntimeError("Docker validation failed; inspect evidence privately")
    return result.stdout


def main() -> None:
    ids = docker(
        "ps", "-aq", "--filter", "label=com.docker.compose.project=authlab-network-11"
    ).split()
    assert len(ids) == 3
    rows = json.loads(docker("inspect", *ids))
    services = {row["Config"]["Labels"]["com.docker.compose.service"]: row for row in rows}
    assert set(services) == {"network-api", "postgres", "ssh-audit"}
    for name, row in services.items():
        host = row["HostConfig"]
        assert row["State"]["Status"] == "running" and row["State"]["Health"]["Status"] == "healthy"
        assert row["Config"]["User"] == ("70:70" if name == "postgres" else "10001:10001")
        assert host["ReadonlyRootfs"] and not host["Privileged"]
        assert host["CapDrop"] == ["ALL"] and "no-new-privileges:true" in host["SecurityOpt"]
        assert 0 < host["Memory"] <= 1073741824 and 0 < host["NanoCpus"] <= 1000000000
        assert 0 < host["PidsLimit"] <= 96 and "/tmp" in host["Tmpfs"]
        assert not host.get("PortBindings") and not host.get("PublishAllPorts")
        assert all(not value for value in row["NetworkSettings"]["Ports"].values())
        assert all(not mount["RW"] for mount in row["Mounts"] if mount["Type"] == "bind")
        expected = (
            {"authlab-network-11_audit_control"}
            if name == "postgres"
            else {"authlab-network-11_audit_net"}
        )
        if name == "network-api":
            expected.add("authlab-network-11_audit_control")
        assert set(row["NetworkSettings"]["Networks"]) == expected
        print(f"PASS {name}: private, healthy, non-root and restricted")
    for network in ("audit_net", "audit_control"):
        row = json.loads(docker("network", "inspect", "authlab-network-11_" + network))[0]
        assert (
            row["Internal"]
            and row["Options"]["com.docker.network.bridge.gateway_mode_ipv4"] == "isolated"
        )
        if network == "audit_net":
            assert (
                row["EnableIPv6"]
                and row["Options"]["com.docker.network.bridge.gateway_mode_ipv6"] == "isolated"
            )
    target = services["ssh-audit"]
    database_ip = services["postgres"]["NetworkSettings"]["Networks"][
        "authlab-network-11_audit_control"
    ]["IPAddress"]
    script = """
import socket
with open('/proc/net/route') as source:
    assert all(line.split()[1] != '00000000' for line in source.readlines()[1:])
with open('/proc/net/ipv6_route') as source:
    for line in source:
        fields=line.split()
        assert not (fields[0]=='0'*32 and fields[1]=='00' and fields[-1]!='lo')
for address,port in [('192.0.2.1',443),('2001:db8::1',443),(DATABASE_IP,5432)]:
    try:
        connection=socket.create_connection((address,port),timeout=0.3)
    except OSError:
        continue
    connection.close()
    raise RuntimeError('Unexpected egress')
try:
    socket.getaddrinfo('outside.example.invalid',443)
except OSError:
    pass
else:
    raise RuntimeError('External DNS unexpectedly resolved')
for address in ('10.253.92.10','fd73:6175:7468:b::10'):
    with socket.create_connection((address,2222),timeout=1) as connection:
        assert connection.recv(255).startswith(b'SSH-2.0-')
print('PASS actual SSH namespace: IPv4/IPv6, no default route, blocked egress/control DB and DNS')
""".replace("DATABASE_IP", repr(database_ip))
    resolver = next(
        mount["Source"] for mount in target["Mounts"] if mount["Destination"] == "/etc/resolv.conf"
    )
    assert target["HostConfig"]["Dns"] == ["127.0.0.1"]
    assert [
        line.strip()
        for line in Path(resolver).read_text().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ] == ["nameserver 127.0.0.1", "options timeout:1 attempts:1"]
    print(
        docker(
            "run",
            "--rm",
            "-i",
            "--network",
            "container:" + target["Id"],
            "--read-only",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges:true",
            "--pids-limit",
            "32",
            "--memory",
            "128m",
            "--cpus",
            "0.25",
            "--mount",
            f"type=bind,src={resolver},dst=/etc/resolv.conf,readonly",
            "--entrypoint",
            "python",
            "distributed-authlab-backend:11-candidate",
            "-",
            source=script,
        ).strip()
    )
    result = subprocess.run(
        [
            "docker",
            "exec",
            "-e",
            "SSH_ORIGINAL_COMMAND=authlab-unsupported-operation",
            target["Id"],
            "/usr/local/bin/authlab-snapshot",
        ],
        capture_output=True,
    )
    assert result.returncode == 126 and not result.stdout
    with TemporaryDirectory(prefix="authlab-sshd-invalid-") as temporary:
        path = Path(temporary) / "invalid.conf"
        path.write_text("InvalidAuthLabTestOption yes\n", encoding="ascii")
        path.chmod(0o644)
        result = subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "--network",
                "none",
                "--read-only",
                "--cap-drop",
                "ALL",
                "--security-opt",
                "no-new-privileges:true",
                "--pids-limit",
                "32",
                "--memory",
                "128m",
                "--cpus",
                "0.25",
                "--mount",
                f"type=bind,src={path},dst=/run/invalid.conf,readonly",
                "--entrypoint",
                "/usr/sbin/sshd",
                "distributed-authlab-openssh:10.6_p2-r0-11",
                "-t",
                "-f",
                "/run/invalid.conf",
            ],
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0 and "invalidauthlabtestoption" in result.stderr.lower()
    print("PASS unknown operation and invalid actual OpenSSH configuration rejected")


if __name__ == "__main__":
    main()
