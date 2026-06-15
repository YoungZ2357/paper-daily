"""Entry point: run the digest pipeline once.

Usage:
    python main.py            # use today's local date as run_date
    python main.py 2026-06-15 # explicit arXiv announcement day
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

# Make `src/` and project root importable when run as a plain script.
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

# The digest is Chinese; force UTF-8 stdout so it prints on cp936 consoles.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from config.settings import load_settings  # noqa: E402
from digest.graph import run  # noqa: E402


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    run_date = sys.argv[1] if len(sys.argv) > 1 else None
    settings = load_settings()
    run(settings, run_date=run_date)


if __name__ == "__main__":
    main()
