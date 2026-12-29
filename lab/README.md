# Authorized lab area

Synthetic lab definitions and safe test fixtures. Use only owned or formally authorized targets, synthetic identities and per-installation credentials. Never store secrets or production data here.

PROMPT 09 provides a separate Compose project with Juice Shop and OpenSSH, closed target profiles and real isolation validators. The owner explicitly authorized its private integration on the VPS; Kali validation remains pending. Follow [LAB_SECURITY.md](../docs/LAB_SECURITY.md) for scope, provisioning, tests and limits. Do not connect these targets to existing application/control networks, publish ports, or use them as a worker substitute. Gate/SCA acceptance is recorded in [IMPLEMENTATION_STATUS.md](../docs/IMPLEMENTATION_STATUS.md), not inferred from a running container.
