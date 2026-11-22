"""Download the pinned Hermes Agent source into vendor/hermes-agent (git-ignored).

Hermes only supports an editable install from a source folder, not a wheel, so `uv sync` installs it
from there. Run this once before `uv sync`; CI and the Dockerfile run it too.
"""

from __future__ import annotations

import io
import shutil
import tarfile
import urllib.request
from pathlib import Path

# The commit tested in the 2026-11-21 delegation sandbox.
COMMIT = "a3b993b98a1c679193bd8d4ea99b89ce7614bfde"
URL = f"https://github.com/NousResearch/hermes-agent/archive/{COMMIT}.tar.gz"
DEST = Path(__file__).resolve().parents[1] / "vendor" / "hermes-agent"
STAMP = DEST / ".commit"


def main() -> None:
    if STAMP.exists() and STAMP.read_text().strip() == COMMIT:
        print(f"Hermes {COMMIT[:8]} already in {DEST}")
        return
    print(f"Downloading Hermes {COMMIT[:8]}...")
    with urllib.request.urlopen(URL) as res:
        data = res.read()
    shutil.rmtree(DEST, ignore_errors=True)
    DEST.parent.mkdir(parents=True, exist_ok=True)
    tmp = DEST.parent / "_extract"
    shutil.rmtree(tmp, ignore_errors=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        tar.extractall(tmp, filter="data")
    [top] = list(tmp.iterdir())
    top.rename(DEST)
    tmp.rmdir()
    STAMP.write_text(COMMIT)
    print(f"Hermes ready in {DEST}")


if __name__ == "__main__":
    main()
