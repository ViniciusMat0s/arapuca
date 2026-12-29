"""Inspect and test only the explicitly authorized synthetic laboratory project."""

import json
import subprocess
from pathlib import Path

PROJECT = "authlab-lab-09"


def docker(*arguments: str, input_text: str | None = None) -> str:
    return subprocess.run(
        ["docker", *arguments],
        input=input_text,
        capture_output=True,
        text=True,
        check=True,
        timeout=45,
    ).stdout


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    identifiers = docker(
        "ps", "-q", "--filter", f"label=com.docker.compose.project={PROJECT}"
    ).split()
    require(len(identifiers) == 4, "Expected four synthetic integration services")
    rows = json.loads(docker("inspect", *identifiers))
    services = {row["Config"]["Labels"]["com.docker.compose.service"]: row for row in rows}
    require(
        set(services) == {"juice-shop", "synthetic-ssh", "postgres", "integration-api"},
        "Unexpected service",
    )
    for row in rows:
        host = row["HostConfig"]
        require(not host["PortBindings"], "Host port published")
        require(
            host["ReadonlyRootfs"] and not host["Privileged"],
            "Rootfs/privilege invalid",
        )
        require(host["CapDrop"] == ["ALL"] and not host["CapAdd"], "Capabilities invalid")
        require(
            "no-new-privileges:true" in host["SecurityOpt"],
            "Privilege escalation not blocked",
        )
        require(
            host["Memory"] > 0 and host["NanoCpus"] > 0 and host["PidsLimit"] > 0,
            "Missing resource limits",
        )
        require(
            row["State"]["Health"]["Status"] == "healthy",
            "Unhealthy integration service",
        )
        require(
            all(m["Destination"] != "/var/run/docker.sock" for m in row["Mounts"]),
            "Docker socket exposed",
        )
    network = json.loads(docker("network", "inspect", f"{PROJECT}_lab_net"))[0]
    require(network["Internal"] and network["EnableIPv6"], "Lab must be internal dual stack")
    for family in ("ipv4", "ipv6"):
        require(
            network["Options"].get(f"com.docker.network.bridge.gateway_mode_{family}")
            == "isolated",
            "Gateway must be isolated",
        )
    database_ip = services["postgres"]["NetworkSettings"]["Networks"][
        f"{PROJECT}_integration_control"
    ]["IPAddress"]
    resolver = Path(__file__).resolve().parents[1] / "lab/resolv.conf"
    for service in ("juice-shop", "synthetic-ssh"):
        row = services[service]
        require(
            set(row["NetworkSettings"]["Networks"]) == {f"{PROJECT}_lab_net"},
            "Target connected outside lab",
        )
        require(
            row["Config"]["User"] == ("65532:65532" if service == "juice-shop" else "10001:10001"),
            "Target is root",
        )
        for mount in row["Mounts"]:
            if mount["Type"] == "bind":
                require(
                    mount["Destination"] == "/etc/resolv.conf" and not mount["RW"],
                    "Unexpected target host mount",
                )
        script = """import json,socket
from pathlib import Path
def require(ok,message):
 if not ok: raise RuntimeError(message)
v4=Path('/proc/net/route').read_text().splitlines()[1:]
require(not any(r.split()[1]=='00000000' and int(r.split()[3],16)&1 for r in v4),
        'IPv4 default route')
v6=[line.split() for line in Path('/proc/net/ipv6_route').read_text().splitlines()]
require(not any(r[0]=='0'*32 and r[1]=='00' and int(r[8],16)&1
        and not int(r[8],16)&0x200 for r in v6),'IPv6 default route')
for host,port in [('192.0.2.1',9),('2001:db8::1',9),(DB_IP,5432)]:
 try:
  connection=socket.create_connection((host,port),timeout=1)
 except OSError: pass
 else:
  connection.close()
  raise RuntimeError('Unexpected egress')
try: socket.getaddrinfo('outside.example.invalid',443)
except OSError: pass
else: raise RuntimeError('Unexpected external DNS')
for host,port in [('10.253.91.11',2222),('fd73:6175:7468:9::11',2222)]:
 with socket.create_connection((host,port),timeout=2) as connection:
  require(connection.recv(255).startswith(b'SSH-2.0-'),'Lab positive control failed')
print(json.dumps({'routes':'no default v4/v6','external_and_control':'blocked',
                  'dns':'blocked','internal_v4_v6':'PASS'}))
""".replace("DB_IP", repr(database_ip))
        output = docker(
            "run",
            "--rm",
            "-i",
            "--network",
            f"container:{row['Id']}",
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
            "distributed-authlab-backend:09-candidate",
            "-",
            input_text=script,
        )
        print(service + ": " + output.strip())
    print(
        "PASS real target namespaces: no publication, "
        "privilege/resource/mount controls and lab isolation"
    )


if __name__ == "__main__":
    main()
