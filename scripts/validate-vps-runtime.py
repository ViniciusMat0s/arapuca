"""Read-only checks for the authorized AuthLab VPS Compose project."""

import json
import re
import subprocess
import urllib.error
import urllib.request

PROJECT = "authlab-vps-integration"


def docker(*args: str) -> str:
    return subprocess.run(
        ["docker", *args], capture_output=True, text=True, timeout=30, check=True
    ).stdout


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    identifiers = docker(
        "ps", "-q", "--filter", f"label=com.docker.compose.project={PROJECT}"
    ).split()
    require(len(identifiers) == 4, "Expected exactly four running AuthLab services")
    require(all(re.fullmatch(r"[0-9a-f]{12,64}", value) for value in identifiers), "Invalid ID")
    containers = json.loads(docker("inspect", *identifiers))
    services = {
        value["Config"]["Labels"]["com.docker.compose.service"]: value for value in containers
    }
    require(set(services) == {"postgres", "redis", "backend", "frontend"}, "Unexpected service")
    for service, value in services.items():
        host = value["HostConfig"]
        require(value["State"]["Health"]["Status"] == "healthy", f"{service}: unhealthy")
        require(host["ReadonlyRootfs"], f"{service}: writable root filesystem")
        require(not host["Privileged"], f"{service}: privileged")
        require("ALL" in (host["CapDrop"] or []), f"{service}: capabilities not dropped")
        require(
            "no-new-privileges:true" in (host["SecurityOpt"] or []),
            f"{service}: missing no-new-privileges",
        )
        require(host["Memory"] > 0 and host["NanoCpus"] > 0, f"{service}: missing limits")
        require(
            set(value["NetworkSettings"]["Networks"]) == {f"{PROJECT}_control_net"},
            f"{service}: unexpected network",
        )
        for mount in value["Mounts"]:
            require("docker.sock" not in mount["Destination"], f"{service}: Docker socket mounted")
            if mount["Destination"].startswith("/run/secrets/"):
                require(not mount["RW"], f"{service}: secret mount writable")
        environment = dict(item.split("=", 1) for item in value["Config"]["Env"] if "=" in item)
        for name in ("POSTGRES_PASSWORD", "AUTHLAB_AUTH_ENCRYPTION_KEY", "AUTHLAB_SMTP_PASSWORD"):
            require(name not in environment, f"{service}: secret value in Docker configuration")
        ports = host["PortBindings"] or {}
        if service == "frontend":
            require(set(ports) == {"8080/tcp"}, "Unexpected frontend port")
            require(
                ports["8080/tcp"] == [{"HostIp": "127.0.0.1", "HostPort": "18080"}],
                "Frontend is not restricted to expected loopback",
            )
        else:
            require(not ports, f"{service}: host port published")
    for service, identity in (
        ("backend", "10001:10001"),
        ("frontend", "10001:10001"),
        ("postgres", "70:70"),
    ):
        require(services[service]["Config"]["User"] == identity, f"{service}: unexpected identity")
    backend = services["backend"]["Id"]
    probe = (
        "import errno,sys\n"
        "try:\n"
        " open('/app/app/.authlab-readonly-probe','x').close()\n"
        "except OSError as e:\n"
        " sys.exit(0 if e.errno == errno.EROFS else 1)\n"
        "else:\n"
        " sys.exit(1)\n"
    )
    docker("exec", backend, "python", "-c", probe)
    root = "http://127.0.0.1:18080"
    with urllib.request.urlopen(root, timeout=5) as response:
        require(response.status == 200 and b"<html" in response.read().lower(), "UI unavailable")
    with urllib.request.urlopen(root + "/health/ready", timeout=5) as response:
        require(response.status == 200, "Proxy readiness failed")
        require(
            json.load(response)["checks"] == {"database": "ok", "redis": "ok"},
            "Dependencies unavailable",
        )
    try:
        urllib.request.urlopen(root + "/api/auth/me", timeout=5)
    except urllib.error.HTTPError as error:
        require(error.code == 401, "Unexpected anonymous authentication status")
    else:
        raise RuntimeError("Anonymous request unexpectedly succeeded")
    print(
        json.dumps(
            {"services": 4, "hardening": "PASS", "ui": 200, "readiness": 200, "anonymous": 401}
        )
    )


if __name__ == "__main__":
    main()
