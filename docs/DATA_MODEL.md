# Relational data model (PROMPT 04)

Status: initial implementation proposal, reviewed in code but not yet validated against a live PostgreSQL instance. UUIDs are used as public identifiers. Timestamps are timezone-aware UTC values; PostgreSQL supplies `now()` for creation timestamps. Deactivation and state transitions are preferred over cascaded deletion for domain records.

| Tables | Relationship and purpose |
|---|---|
| `users`, `roles`, `permissions`, `user_roles`, `role_permissions` | RBAC. `role_permissions` is an additional join table required to represent role-to-permission grants. No roles or users are seeded. |
| `environments`, `targets` | Environment owner scopes targets. A target stores a host, port, and authorization reference; it does not accept an arbitrary URL. |
| `campaigns`, `campaign_tasks`, `workers` | A campaign references one approved target; tasks may be assigned to workers. |
| `synthetic_accounts`, `simulated_sessions` | Accounts are attached to a target and store only a credential hash. Simulated sessions store only a token hash and expiry/revocation timestamps. |
| `test_events`, `findings`, `evidence`, `reports` | Events and findings are campaign-scoped. Evidence records reference external storage by opaque key and digest, never an inline payload. Reports reference generated output storage. |
| `audit_logs` | Actor, resource, action, outcome, and timestamp only; avoid request bodies, tokens, passwords, and unrestricted detail blobs. |
| `encryption_key_versions` | Key name/version/status/provider reference only. Key bytes and secret material belong in an external key provider. |

Foreign keys and unique/check constraints protect ownership links, state values, ports, attempts, evidence parent selection, and key versions. Query helpers require a service-provided SQL authorization predicate. The initial authorization service requires both active-user ownership of the environment and a matching RBAC permission; membership/tenant sharing is deliberately not inferred and remains a decision for a future ADR.

## Open decisions

- Whether targets should support IP literals in addition to DNS hostnames, and the exact allow-list validation policy.
- Evidence/report object-store provider, encryption, retention, and deletion semantics.
- Whether session token hashes should be keyed (HMAC) and the key-provider contract.
- PostgreSQL-specific constraints/indexes and retention partitioning after workload evidence exists.
- Ownership transfer and shared-environment membership model.

The initial migration is a single schema baseline. Downgrade drops these tables and is destructive; run only against a disposable database or after an independently approved backup and change plan.
