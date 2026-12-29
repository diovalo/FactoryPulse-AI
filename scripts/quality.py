"""Reject tracked credentials, private inputs and build products without printing values."""

import re
import subprocess
from pathlib import Path

FORBIDDEN = {".npmrc", ".pypirc", "project_brief.txt", ".netrc", "id_rsa", "id_ed25519"}
BANNED = {
    "data",
    "artifacts",
    "mlruns",
    "node_modules",
    "dist",
    ".venv",
    ".tools",
    ".qa",
    "secrets",
}
SECRET = re.compile(
    rb"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----|"
    rb"(?:gh[pousr]_|github_pat_|sk-proj-)[a-zA-Z0-9_-]{24,}|"
    rb"AKIA[A-Z0-9]{16}|"
    rb"(?i:https?|postgresql(?:\+psycopg)?)://[^/\s:@]+:[^/\s@$]{6,}@|"
    rb"(?im:^\s*[\w.-]*(?:password|secret|token|api_key)[ \t]*[:=][ \t]*(?!self\.)['\"]?[a-zA-Z0-9_/+=.-]{16,})"
)


def forbidden(file):
    path = Path(file.lower())
    return (
        path.name in FORBIDDEN
        or bool(BANNED.intersection(path.parts))
        or path.suffix in {".pem", ".key", ".pfx", ".p12", ".log", ".env", ".joblib", ".pt", ".npz"}
        or (path.name.startswith(".env") and path.name != ".env.example")
    )


def main():
    tracked = subprocess.check_output(["git", "ls-files", "--stage", "-z"]).decode().split("\0")
    errors = []
    for entry in filter(None, tracked):
        fields, file = entry.split("\t", 1)
        mode, oid, _ = fields.split()
        if (
            forbidden(file)
            or mode not in {"100644", "100755"}
            or SECRET.search(subprocess.check_output(["git", "cat-file", "blob", oid]))
        ):
            errors.append(file)
    if errors:
        raise SystemExit("Review tracked paths: " + ", ".join(errors))
    print("Tracked-file checks passed")


if __name__ == "__main__":
    main()
