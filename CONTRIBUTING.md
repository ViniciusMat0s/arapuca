# Contributing

## Licensing

Project-owned source code is licensed under Apache-2.0; see `LICENSE` and `NOTICE`.
Submit contributions only when you have authority to license them under the project's
terms. Preserve third-party copyright/license notices and identify their origin.
Do not apply the project's license to third-party code or assume that the entire
container stack has a single license. This policy does not create a separate CLA or
assert that unreviewed third-party material is cleared for redistribution.

## Project scope

Contributions must follow the defensive limits in section 1.2 of `Distributed_AuthLab_Plano_Mestre_Codex.md`. Work is limited to owned, synthetic, or formally authorized lab environments. Do not add real credentials, real user data, arbitrary-target automation, or capabilities excluded by the plan.

## Development environment

- Develop on Windows natively; do not use WSL.
- Run Linux services and real integration tests only in the authorized Kali VM.
- Do not assume a service, runtime, package, or command exists until its phase adds the relevant manifests and setup instructions.
- Never commit `.env` files, keys, certificates, database dumps, logs, or generated secrets.

## Prompt-stage workflow

Each requested prompt is one bounded change. Inspect the current branch, working tree, and existing files first. Preserve unrelated changes. Implement only the current phase, run the checks that apply, record unavailable or inapplicable checks with reasons, and update `docs/IMPLEMENTATION_STATUS.md`.

The normal publication flow uses the authorized persistent work branch, a Codex security review, an applicable G1 scan, a signed commit, and a push of that branch followed by remote SHA verification. Do not push directly to `main` or `develop`, force-push, or bypass repository controls. A pull request is not required by default under the current project-owner decision; create one only if explicitly requested. If signing, authorization, or a required gate is unavailable, leave the changes local and report the blocker.

## Branches and commits

- `main`: protected stable integration branch; do not push prompt work directly.
- `develop`: reserved integration branch; do not push prompt work directly.
- `feature/<short-description>`: planned work and prompt stages.
- `fix/<short-description>`: corrective work.
- `security/<short-description>`: security fixes; keep sensitive details private until remediation.

Use concise imperative commit subjects, for example `docs: add repository foundation`. Keep each commit scoped to one prompt stage and include only files changed for that stage. Commits must use the repository's authorized signing identity.

## Validation

For documentation-only changes, inspect the rendered Markdown, run `git diff --check`, validate expected paths and ignore rules, and scan the working tree for secrets with the available approved scanner. Application tests, lint, SAST, SCA, IaC, and container checks are required when relevant files and tooling exist; do not report them as passed when they are not applicable or unavailable. See `docs/TEST_STRATEGY.md`.
