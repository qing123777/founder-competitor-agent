"""The one check command: lint, typecheck, all tests (end-to-end included), build.

Run it with `uv run python scripts/check.py`. CI runs exactly this.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
NPM = shutil.which("npm") or "npm"

STEPS: list[tuple[str, list[str], Path]] = [
    ("lint python", ["ruff", "check", "."], ROOT),
    ("format python", ["ruff", "format", "--check", "."], ROOT),
    ("lint web", [NPM, "run", "lint"], WEB),
    ("typecheck python", ["pyright"], ROOT),
    ("typecheck web", [NPM, "run", "typecheck"], WEB),
    ("build web", [NPM, "run", "build"], WEB),  # the end-to-end test serves this build
    ("test web", [NPM, "run", "test"], WEB),
    ("test python", ["pytest", "-q"], ROOT),
]


def main() -> int:
    for name, cmd, cwd in STEPS:
        print(
            f"\n=== {name}: {' '.join(Path(c).name if i == 0 else c for i, c in enumerate(cmd))}", flush=True
        )
        if subprocess.run(cmd, cwd=cwd).returncode != 0:
            print(f"\nFAILED: {name}")
            return 1
    if shutil.which("docker"):
        # The app's image, and the NLI service's, which runs apart (#16).
        for tag, dockerfile in (("pricing-agent", "Dockerfile"), ("pricing-nli", "nli.Dockerfile")):
            print(f"\n=== build image: docker build -f {dockerfile}", flush=True)
            if (
                subprocess.run(["docker", "build", "-f", dockerfile, "-t", tag, "."], cwd=ROOT).returncode
                != 0
            ):
                print(f"\nFAILED: build image {dockerfile}")
                return 1
    else:
        print("\n(skipped image build: docker is not installed here; CI builds it)")
    print("\nAll checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
