"""Inspect only the private PROMPT 10 project; never print raw inspect/env output."""

import json
import subprocess


def docker(*args: str, source: str | None = None) -> str:
    result = subprocess.run(
        ["docker", *args], input=source, text=True, capture_output=True, check=False
    )
    if result.returncode:
        raise RuntimeError("Docker validation operation failed; inspect evidence privately")
    return result.stdout


def main() -> None:
    ids = docker("ps", "-aq", "--filter", "label=com.docker.compose.project=authlab-web-10").split()
    if len(ids) != 2:
        raise RuntimeError("Expected exactly the two phase 10 services, without workers")
    rows = json.loads(docker("inspect", *ids))
    by_service = {row["Config"]["Labels"]["com.docker.compose.service"]: row for row in rows}
    assert set(by_service) == {"postgres", "web-api"}
    for service, row in by_service.items():
        host = row["HostConfig"]
        assert row["State"]["Status"] == "running" and row["State"]["Health"]["Status"] == "healthy"
        assert row["Config"]["User"] in {"70:70", "10001:10001"}
        assert host["ReadonlyRootfs"] and host["CapDrop"] == ["ALL"]
        assert "no-new-privileges:true" in host["SecurityOpt"]
        assert 0 < host["PidsLimit"] <= 192 and 0 < host["Memory"] <= 1073741824
        assert 0 < host["NanoCpus"] <= 2000000000
        assert not host["Privileged"] and not host.get("PublishAllPorts")
        assert not host.get("PortBindings")
        assert all(not value for value in row["NetworkSettings"]["Ports"].values())
        assert "/tmp" in host["Tmpfs"]
        assert all(not mount["RW"] for mount in row["Mounts"] if mount["Type"] == "bind")
        networks = set(row["NetworkSettings"]["Networks"])
        expected = {"authlab-web-10_web_control"}
        if service == "web-api":
            expected.add("authlab-lab-09_lab_net")
        assert networks == expected
        print(
            f"PASS {service}: healthy, non-root, bounded, read-only, private networks, zero ports"
        )
    for name in ("authlab-web-10_web_control", "authlab-lab-09_lab_net"):
        network = json.loads(docker("network", "inspect", name))[0]
        assert network["Internal"] and network["Driver"] == "bridge"
        assert network["Options"]["com.docker.network.bridge.gateway_mode_ipv4"] == "isolated"
    script = """
import json, urllib.request, urllib.error
with urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=2) as response:
    assert response.status == 200 and json.load(response)['status'] == 'alive'
try:
    urllib.request.urlopen('http://127.0.0.1:8000/api/auth/me', timeout=2)
except urllib.error.HTTPError as error:
    assert error.code == 401
else:
    raise RuntimeError('Anonymous access unexpectedly accepted')
with open('/proc/net/route') as source:
    assert all(line.split()[1] != '00000000' for line in source.readlines()[1:])
print('PASS live HTTP, anonymous denied and no IPv4 default route')
"""
    print(docker("exec", "-i", by_service["web-api"]["Id"], "python", "-", source=script).strip())


if __name__ == "__main__":
    main()
