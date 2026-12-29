"""Verify the public-image exception without weakening detection of credentials."""

import argparse
import json
import re
import secrets
import shutil
import subprocess
import tempfile
from pathlib import Path


def check_case(scanner: str, config: Path, relative: str, content: str, detected: bool) -> None:
    with tempfile.TemporaryDirectory(prefix="authlab-secret-control-") as directory:
        root = Path(directory)
        workspace = root / "workspace"
        fixture = workspace / relative
        fixture.parent.mkdir(parents=True)
        fixture.write_text(content, encoding="utf-8")
        report = root / "redacted.json"
        result = subprocess.run(
            [
                scanner,
                "dir",
                "--config",
                str(config),
                "--redact",
                "--no-banner",
                "--report-format",
                "json",
                "--report-path",
                str(report),
                str(workspace),
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if result.returncode not in (0, 1) or not report.is_file():
            raise RuntimeError("Secret scanner execution failed")
        findings = json.loads(report.read_text(encoding="utf-8"))
        generic_detected = any(item["RuleID"] == "generic-api-key" for item in findings)
        if generic_detected != detected or result.returncode != int(detected):
            raise RuntimeError("Secret scanner control failed")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gitleaks", default=shutil.which("gitleaks"))
    args = parser.parse_args()
    if not args.gitleaks:
        parser.error("Gitleaks must be installed or supplied with --gitleaks")
    repository = Path(__file__).resolve().parents[1]
    config = repository / ".gitleaks.toml"
    compose = repository / "infrastructure" / "compose.valkey-evaluation.yml"
    match = re.search(r"^\s+image:\s+(\S+)", compose.read_text(encoding="utf-8"), re.MULTILINE)
    if match is None:
        raise RuntimeError("The reviewed image reference is missing")
    image = match.group(1)
    tag = image.partition("@")[0]
    canary = secrets.token_hex(24)
    check_case(args.gitleaks, config, "docs/ADR.md", f"image: {tag}\n", False)
    check_case(args.gitleaks, config, "docker-compose.yml", f"image: {tag}\n", False)
    check_case(args.gitleaks, config, "docs/ADR.md", f"image: {image}\n", False)
    check_case(
        args.gitleaks,
        config,
        "docs/ADR.md",
        f'image: {image}; api_key="{canary}"\n',
        True,
    )
    check_case(args.gitleaks, config, "docs/ADR.md", f'api_key="{canary}"; image: {tag}\n', True)
    check_case(args.gitleaks, config, "unapproved.yml", f"image: {tag}\n", True)
    changed = tag[:-1] + "0"
    check_case(args.gitleaks, config, "docs/ADR.md", f"image: {changed}\n", True)
    print("PASS: reviewed public reference allowed; canary, other path and changed tag detected")


if __name__ == "__main__":
    main()
