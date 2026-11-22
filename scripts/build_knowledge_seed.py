"""Build the knowledge base seed file from the drafted rows: read each source page, check every fact, keep
what passes.

    uv run python scripts/build_knowledge_seed.py               # read the official pages live
    uv run python scripts/build_knowledge_seed.py --pages DIR   # or saved pages (index.json: URL -> file)

Writes `data/knowledge_base/seed.json` and prints every rejected fact with its reason. The app rebuilds the
knowledge base from that file at every start. Run by hand at build time only, never by the agents.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from knowledge_drafts import DATASETS, DRAFTS  # noqa: E402

from pricing_agent.knowledge_seed import build_seed  # noqa: E402
from pricing_agent.providers import FetchedPage, Fetcher, FetchError, SavedPageFetcher  # noqa: E402

SEED = ROOT / "data" / "knowledge_base" / "seed.json"


class PlainFetcher:
    """A plain HTTP GET, as a browser would send it. Pages that need JavaScript or block bots fail here."""

    def fetch(self, url: str) -> FetchedPage:
        req = urllib.request.Request(
            url, headers={"User-Agent": "Mozilla/5.0 (pricing-evidence seed builder)"}
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as res:
                return FetchedPage(url=url, html=res.read().decode("utf-8", "replace"))
        except (urllib.error.URLError, TimeoutError) as exc:
            raise FetchError(f"{url}: {exc}") from exc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pages", type=Path, help="folder of saved pages instead of live reads")
    parser.add_argument("--date", type=date.fromisoformat, help="the day the pages were read (default today)")
    args = parser.parse_args()
    fetcher: Fetcher = SavedPageFetcher(args.pages) if args.pages else PlainFetcher()

    seed, rejected = build_seed(DRAFTS, fetcher, today=args.date or date.today(), datasets=DATASETS)
    seed = {
        "about": "Built by scripts/build_knowledge_seed.py from scripts/knowledge_drafts.py. Do not edit.",
        **seed,
    }
    SEED.parent.mkdir(parents=True, exist_ok=True)
    SEED.write_text(json.dumps(seed, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    kept = sum(len(c["facts"]) + len(c["tags"]) for c in seed["companies"])
    print(
        f"{len(seed['companies'])} companies, {kept} facts and tags kept, {len(rejected)} rejected -> {SEED}"
    )
    for r in rejected:
        print(f"  rejected {r['company']}: {r['item']} ({r['reason']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
