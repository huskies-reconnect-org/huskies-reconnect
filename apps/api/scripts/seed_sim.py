"""Seed or remove the simulated cohort (app/demo_sim.py) in the database from DATABASE_URL.

    python scripts/seed_sim.py            # dry run: what would be created
    python scripts/seed_sim.py --yes      # create / refresh (no AI calls)
    python scripts/seed_sim.py --remove --yes

Simulated students are fictional, labeled, can't sign in, and only appear on the admin
Impact page under "Simulated cohort". They never count in the live numbers.
"""
import argparse
import asyncio
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import psycopg  # noqa: E402

from app import demo_sim  # noqa: E402
from app.config import get_settings  # noqa: E402


async def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--remove", action="store_true")
    p.add_argument("--yes", action="store_true")
    args = p.parse_args()
    url = get_settings().database_url
    print(f"Target database host: {urlsplit(url).hostname}")
    if not args.yes:
        students, conns = demo_sim.build()
        status = Counter(c.status for c in conns)
        print(f"Dry run. Would create {len(students)} simulated students in {len(demo_sim.SIM_CODES)} "
              f"{demo_sim.SIM_TERM} courses, {len(conns)} requests ({dict(status)}). Re-run with --yes.")
        return
    async with await psycopg.AsyncConnection.connect(url) as conn:
        if args.remove:
            print(f"Removed {await demo_sim.remove(conn)} simulated students.")
        else:
            print(f"Seeded: {await demo_sim.seed(conn)}")


if __name__ == "__main__":
    asyncio.run(main())
