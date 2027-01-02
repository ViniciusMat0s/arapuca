# ARAPUCA

> Distributed platform for defensive research, simulation, and auditing of authentication mechanisms in controlled and explicitly authorized environments.

<p align="center">
  <strong>Security Research · Authentication Testing · Distributed Workers · Defensive Analysis</strong>
</p>

---

## Overview

**ARAPUCA** is a research laboratory designed to technically evaluate authentication mechanisms and defensive controls implemented by applications and services.

The platform is intended to run reproducible experiments in owned, synthetic, or formally authorized environments. Through synthetic clients and sessions, audit engines, isolated workers, and centralized evidence analysis, ARAPUCA makes it possible to observe how different security controls respond to controlled scenarios.

The goal is not to bypass security mechanisms, but to **measure, document, and evaluate their effectiveness** under known testing conditions.

### Project objectives

- Evaluate authentication, session, and access-control policies.
- Simulate independent, traceable clients and sessions.
- Assess rate limiting, progressive lockouts, and authentication challenges.
- Analyze security configurations and events from supported services.
- Orchestrate audit tasks across isolated workers.
- Correlate events and evidence to produce reproducible results.
- Generate technical reports containing findings, limitations, and recommendations.
- Apply secure engineering principles throughout the architecture.

---

## Scope and responsible use

ARAPUCA is designed exclusively for:

- Local laboratories and isolated networks.
- Applications and services owned by the operator.
- Staging, training, and testing environments.
- Targets covered by explicit and documented authorization.
- Synthetic clients, accounts, sessions, and data.

The project **does not include** mechanisms for distributing password attempts through third-party proxies or IP addresses, evading rate limits, automatically solving or bypassing CAPTCHAs, disguising origins, hiding activity, or circumventing authentication controls.

Worker distribution is intended to parallelize benign auditing and evidence-processing tasks within an authorized laboratory scope. The platform must validate targets on the backend and stop operations whenever the permitted scope cannot be confirmed.

---

## Architecture

ARAPUCA uses a modular, distributed architecture. The central API handles authentication, authorization, and business rules; the task queue distributes work; isolated workers execute bounded operations; and the analysis and reporting components consolidate the results.

```mermaid
flowchart TD
    U[Operator] --> FE[React Frontend]
    FE --> API[FastAPI API]
    API --> AUTH[Authentication and Authorization]
    AUTH --> CM[Campaign Manager]
    API <--> DB[(PostgreSQL)]
    CM --> Q[Redis / Task Queue]
    Q --> W[Isolated Workers]
    W --> WEB[Web Audit Engine]
    W --> NET[Network Audit Engine]
    WEB --> LAB[Authorized Lab Environment]
    NET --> LAB
    W --> EC[Event Collector]
    EC --> AE[Analysis Engine]
    AE --> REP[Reporting Engine]
    REP --> FE
    API --> AUD[Audit Log]
```

### Main components

| Component | Responsibility |
|---|---|
| **Frontend** | Operator interface, campaign views, results, and reports. |
| **API** | Central entry point, request validation, and service exposure. |
| **Authentication** | User identity, login, and session management. |
| **Authorization / RBAC** | Backend-enforced permissions and privileges. |
| **Campaign Manager** | Campaign creation, scope validation, execution, and tracking. |
| **Task Queue** | Asynchronous task distribution. |
| **Workers** | Isolated execution of authorized tasks. |
| **Web Audit Engine** | Controlled assessment of web applications and defensive mechanisms. |
| **Network Audit Engine** | Configuration and security-event inspection for supported network services. |
| **Session & Client Simulator** | Creation of synthetic, traceable clients and sessions. |
| **Event Collector** | Collection and normalization of execution events. |
| **Analysis Engine** | Evidence correlation and result classification. |
| **Reporting Engine** | Technical report generation and export. |
| **Audit Log** | Traceable record of administrative operations and relevant events. |

### Planned directory structure

The structure below represents the planned architecture. Directories and modules will be implemented incrementally.

```text
arise/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── engines/
│   │   │   ├── web/
│   │   │   └── network/
│   │   ├── orchestrator/
│   │   ├── workers/
│   │   ├── analyzers/
│   │   ├── audit/
│   │   └── reporting/
│   ├── tests/
│   ├── pyproject.toml
│   └── Dockerfile
├── frontend/
├── lab/
├── infrastructure/
├── security/
├── docs/
├── scripts/
├── .github/
│   └── workflows/
├── docker-compose.yml
├── README.md
├── SECURITY.md
├── CONTRIBUTING.md
└── CHANGELOG.md
```

---

## Technology stack

The project's defined technology stack is:

| Layer | Technology | Purpose |
|---|---|---|
| Backend | Python | Services and audit-engine implementation. |
| API | FastAPI | HTTP API and OpenAPI documentation. |
| Validation | Pydantic | Data validation and configuration. |
| ORM | SQLAlchemy | Database access and persistence. |
| Migrations | Alembic | Versioned database schema changes. |
| Database | PostgreSQL | Relational persistence. |
| Queue and cache | Redis | Asynchronous messaging and orchestration support. |
| Workers | Celery | Distributed task execution. |
| Frontend | React + TypeScript | Typed, modular web interface. |
| Frontend build | Vite | Frontend development and bundling. |
| Containers | Docker | Service packaging and isolation. |
| Local orchestration | Docker Compose | Local development environment. |
| Testing | Pytest and JavaScript ecosystem tools | Automated validation. |
| Observability | Structlog, Prometheus, Grafana, and OpenTelemetry | Logging, metrics, and tracing. |

Exact dependency versions must be pinned in the project's configuration and lock files.

---

## Planned capabilities

### 1. Identity and access management

- User authentication.
- Session management.
- Role-Based Access Control (RBAC).
- MFA for administrative accounts.
- Logging of authentication events and privilege changes.

### 2. Environment and campaign management

- Laboratory environment registration.
- Explicit definition of authorized scope.
- Audit campaign configuration.
- Backend validation of targets and parameters.
- Execution-state tracking and cancellation.

### 3. Client and session simulation

- Synthetic clients with unique identifiers.
- Independent and traceable sessions.
- Simulated device profiles.
- Isolated cookie jars per client.
- Event association with campaigns and sessions.

Simulation is intended to observe session recognition, expiration, revocation, correlation, and defensive controls. It must not be used to conceal operation origins or evade security mechanisms.

### 4. Audit engines

**Web Audit Engine**

Designed for controlled assessment of web applications, including response observation, session policies, and defensive-mechanism behavior.

**Network Audit Engine**

Structured around adapters for supported protocols and services. The initial implementation plan includes SSH, FTP, and RDP, focusing on configuration inspection, event collection, and defensive assessment in a laboratory environment.

### 5. Distributed orchestration

- Task queuing.
- Asynchronous worker execution.
- Concurrency and execution-time limits.
- Process isolation and least-privilege permissions.
- Task tracking and failure handling.
- Safe operation cancellation.

### 6. Analysis and evidence

Collected events will be normalized and correlated to produce contextualized results. Classification must account for evidence, limitations, and possible false positives.

Planned analysis states:

- `PROTECTION_NOT_OBSERVED`
- `PROTECTION_OBSERVED`
- `PROTECTION_INSUFFICIENT`
- `PROTECTION_EFFECTIVE_IN_TEST`
- `INCONCLUSIVE`

A positive result in one test scenario does not guarantee protection against every possible scenario.

### 7. Reporting

Technical reports are expected to include:

- Campaign and environment identification.
- Authorized scope and audit period.
- Methodology and components used.
- Results and evidence.
- Limitations and confidence level.
- Risk classification.
- Technical recommendations.

Planned export formats: **PDF, JSON, and CSV**.

---

## Security by design

Security is an architectural requirement, not a final development phase. The following principles guide implementation:

- **Backend as the trust boundary:** authorization decisions must not depend on the frontend.
- **Least privilege:** users, services, and workers receive only the permissions they need.
- **Defense in depth:** authentication, authorization, isolation, encryption, monitoring, and testing work together.
- **Fail securely:** failures in critical validation must stop the operation.
- **Explicit scope:** workers may only access previously registered and authorized targets.
- **Secrets outside the repository:** credentials and keys must never be committed.
- **Secure logging:** passwords, tokens, complete cookies, and keys must not be logged.
- **Traceability:** administrative operations and campaigns must produce auditable events.

### Planned security controls

- Backend-enforced RBAC.
- MFA for administrators.
- CSRF protection and session policies.
- Secure password hashing with Argon2.
- Sensitive-data encryption and key management.
- SSRF protection and destination validation.
- Network and container isolation.
- Execution and resource limits.
- Operation auditing.
- Static analysis, dependency scanning, and container-image scanning.
- Authentication, authorization, and isolation tests.

### Security references

The project uses the following technical references, among others:

- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/pubs/sp/800/218/final)
- [OWASP Application Security Verification Standard (ASVS)](https://owasp.org/www-project-application-security-verification-standard/)
- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [OWASP API Security Top 10](https://owasp.org/www-project-api-security/)
- [OWASP Software Assurance Maturity Model (SAMM)](https://owasp.org/www-project-samm/)
- [SLSA](https://slsa.dev/)
- [FIRST CVSS](https://www.first.org/cvss/)

---

## Development environment

### Development environment

The application is intended to run natively on Windows, macOS, and Linux using platform-supported Python/Node tooling; WSL is not required for Windows development. Docker Compose is an optional cross-platform way to run its development services on a machine with Docker Engine/Compose (Docker Desktop on Windows/macOS). Kali is one Linux integration-test environment, not a product runtime requirement. The backend foundation uses Python 3.12+ and `uv`.

### Current execution status

This repository is being built prompt by prompt. The backend API, React/TypeScript interface, and development Compose baseline are available. Fresh installations use PostgreSQL, Valkey (under the existing `redis` service/client name), backend, and frontend. The hardened runtime was validated on a private Linux VPS; Windows native development remains supported. Existing Redis volumes need a separate migration plan. Administrative target APIs, a closed SSRF resolver, and a separate hardened Juice Shop/OpenSSH laboratory are implemented; real IPv4/IPv6 isolation was validated on the authorized VPS. Workers, production deployment, and Kali validation remain pending. See [`docs/LAB_SECURITY.md`](docs/LAB_SECURITY.md) for the lab boundary and deliberate limits of the hardened Juice Shop variant. See [`backend/README.md`](backend/README.md), [`frontend/README.md`](frontend/README.md), [`docs/CONTAINERS.md`](docs/CONTAINERS.md), and [`docs/VPS_INTEGRATION.md`](docs/VPS_INTEGRATION.md) for execution and limits. The inventory is in [`docs/CONTAINER_LICENSES.md`](docs/CONTAINER_LICENSES.md); the AuthLab license itself awaits its rights holder. Frontend resource pages retain typed empty states until their corresponding UI integrations are implemented. Contribution/testing policies are in [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`docs/TEST_STRATEGY.md`](docs/TEST_STRATEGY.md).

When Linux lab services are added, validate them in the authorized Kali VM as one supported integration environment. Do not expose lab services to public networks or use real accounts or targets.

---

## Testing and quality strategy

Implementation must be validated at multiple levels:

- **Unit tests:** business rules, validation, services, and isolated components.
- **Integration tests:** API, database, Redis, and workers.
- **End-to-end tests:** essential platform and interface workflows.
- **Security tests:** authentication, authorization, isolation, scope validation, and malicious-input handling.
- **Static analysis:** detection of code issues and insecure patterns.
- **Dependency scanning:** identification of known vulnerabilities.
- **Container scanning:** validation of images and infrastructure configuration.

A feature is considered complete only when it has documented requirements, a working implementation, passing tests, error handling, appropriate logging, and updated documentation.

---

## Roadmap

Development will be incremental. The versions below are planned milestones and should not be interpreted as features that are already available.

| Version | Milestone |
|---|---|
| 0.1 | Foundation: backend, frontend, database, and local infrastructure |
| 0.2 | Authentication, sessions, and RBAC |
| 0.3 | Isolated laboratory environment |
| 0.4 | Web Audit Engine |
| 0.5 | Network Audit Engine |
| 0.6 | Session & Client Simulator |
| 0.7 | Workers and distributed orchestration |
| 0.8 | Analysis Engine |
| 0.9 | Reporting and monitoring |
| 1.0 | Hardening, testing, documentation, and stable release |

The status of each milestone should be updated as deliverables are verified in the repository.

---

## Technical documentation

Complementary documentation will be maintained in `docs/`:

| Document | Description |
|---|---|
| `ARCHITECTURE.md` | Architecture and components. |
| `THREAT_MODEL.md` | Threat model and mitigations. |
| `SECURITY_REQUIREMENTS.md` | Security requirements. |
| `ADR.md` | Architectural Decision Records. |
| `TEST_STRATEGY.md` | Testing strategy and levels. |
| `DEPLOYMENT.md` | Deployment procedures. |
| `DISASTER_RECOVERY.md` | Disaster recovery. |
| `DATA_RETENTION.md` | Data retention and disposal. |

Other important files:

- `SECURITY.md`: security policy and responsible vulnerability disclosure.
- `CONTRIBUTING.md`: contribution guidelines.
- `CHANGELOG.md`: change history.

---

## Contributing

Contributions are welcome, provided they remain within the project's defensive scope and security requirements.

Before proposing a change:

1. Read the technical documentation.
2. Verify that the change respects the authorized-use scope.
3. Add tests for the modified behavior.
4. Run the available checks.
5. Document relevant architectural or security changes.

Do not include credentials, tokens, private keys, sensitive real-world data, or unauthorized evidence in commits or pull requests.

---

## Project status

**In development.**

ARAPUCA is being built incrementally, focusing on a secure foundation, modularity, traceability, and reproducibility. Features described as planned or expected must not be interpreted as already implemented.

---

## License

Project-owned source code is licensed under the [Apache License, Version 2.0](LICENSE).
Copyright 2026–2027 Vinicius Matos. See [NOTICE](NOTICE).

Third-party components retain their respective licenses and notices; this grant does not relicense dependencies or container contents. See [the dependency inventory](docs/CONTAINER_LICENSES.md). Source licensing does not constitute production approval or a published binary release.

---

<p align="center">
  <strong>ARAPUCA</strong><br>
  Controlled research. Reproducible evidence. Security by design.
</p>
