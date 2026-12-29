"""Package reviewed versionable source for private transfer, without Git or local secrets."""

import argparse
import gzip
import hashlib
import io
import json
import subprocess
import tarfile
from pathlib import Path, PurePosixPath


def package(output: Path) -> dict[str, str | int]:
    repository = Path(__file__).resolve().parents[1]
    output = output.resolve()
    if output.is_relative_to(repository):
        raise ValueError("The source bundle must stay outside the repository")
    if output.exists():
        raise ValueError("Refusing to overwrite an existing source bundle")
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=repository,
        capture_output=True,
        check=True,
    )
    entries: list[tuple[str, bytes]] = []
    forbidden = {".git", ".ssh", ".venv", "node_modules", "secrets", "vault", "logs"}
    forbidden_suffixes = {".key", ".pem", ".p12", ".pfx", ".ppk", ".db", ".sqlite3", ".log"}
    for raw in sorted(set(result.stdout.split(b"\0")) - {b""}):
        relative = PurePosixPath(raw.decode("utf-8"))
        if (
            relative.is_absolute()
            or ".." in relative.parts
            or forbidden.intersection(relative.parts)
            or relative.suffix.lower() in forbidden_suffixes
            or relative.name.startswith(".env")
            and not relative.name.endswith(".example")
        ):
            raise ValueError("A forbidden source path was selected; transfer blocked")
        source = repository / relative
        if source.is_symlink() or not source.resolve().is_relative_to(repository):
            raise ValueError("Symlinks or paths outside the repository are not allowed")
        if not source.is_file():
            raise ValueError("A versionable source file is missing")
        content = source.read_bytes()
        if len(content) > 10_000_000:
            raise ValueError("Unexpectedly large source file; review before transfer")
        if relative.suffix == ".sh":
            content = content.replace(b"\r\n", b"\n")
        entries.append((str(relative), content))
    manifest = "".join(
        f"{hashlib.sha256(content).hexdigest()}  {relative}\n" for relative, content in entries
    ).encode("utf-8")
    with (
        output.open("xb") as destination,
        gzip.GzipFile(filename="", mode="wb", fileobj=destination, mtime=0) as compressed,
        tarfile.open(fileobj=compressed, mode="w") as bundle,
    ):
        for relative, content in [*entries, ("SOURCE_MANIFEST.sha256", manifest)]:
            info = tarfile.TarInfo(relative)
            info.size = len(content)
            info.mode = 0o755 if relative.endswith(".sh") else 0o644
            info.mtime = 0
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            bundle.addfile(info, io.BytesIO(content))
    with output.open("rb") as source_bundle:
        digest = hashlib.file_digest(source_bundle, "sha256").hexdigest()
    return {
        "bundle": str(output),
        "sha256": digest,
        "source_files": len(entries),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(package(args.output)))
