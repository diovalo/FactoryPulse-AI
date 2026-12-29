"""Build the isolated CPU stack from the official archive and pinned sources."""

import subprocess
import sys

from factorypulse.fd001.source import ROOT


def step(module, *args):
    print("Starting", module, *args, flush=True)
    subprocess.run([sys.executable, "-m", module, *args], check=True)


def main():
    step("alembic", "upgrade", "head")
    step("factorypulse.fd001")
    out = ROOT / "artifacts/fd001-v1"
    if not out.exists():
        step("factorypulse.training", "--device", "cpu")
    marker = ROOT / "artifacts/.bootstrap-complete"
    if not marker.exists():
        for phase in ("evaluation", "registry", "monitoring", "explain"):
            step("factorypulse." + phase)
    step("factorypulse.api.store")
    marker.touch()


if __name__ == "__main__":
    main()
