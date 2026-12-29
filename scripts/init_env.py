"""Create local Compose credentials exactly once without printing them."""

import os
import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]
env = root / ".env"
if not env.exists():
    with os.fdopen(os.open(env, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as stream:
        for line in (root / ".env.example").read_text().splitlines():
            if line.endswith("PASSWORD="):
                line += secrets.token_hex(32)
            print(line, file=stream)
