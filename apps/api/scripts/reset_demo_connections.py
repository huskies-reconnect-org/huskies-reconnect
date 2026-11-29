"""Put the presenter's pack back to its demo starting point between rehearsals.

    python scripts/reset_demo_connections.py --presenter you@northeastern.edu          # dry run
    python scripts/reset_demo_connections.py --presenter you@northeastern.edu --yes    # reset
    python scripts/reset_demo_connections.py --presenter you@northeastern.edu --empty --yes

Removes every connection between the presenter and demo students (so "Connect" shows
again on Maya), then lays down the starting pack from app/demo_pack.py: Jordan and
Priya from CS5200, Daniel and Ethan from CS5100, and waiting requests from Aisha,
Sofia and Lucas.
--empty skips the starting pack. Real students' connections are never changed.
"""
import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import psycopg  # noqa: E402

from app import demo_pack  # noqa: E402
from app.config import get_settings  # noqa: E402


async def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--presenter", required=True)
    p.add_argument("--empty", action="store_true", help="only remove; don't add the starting pack")
    p.add_argument("--yes", action="store_true")
    args = p.parse_args()
    async with await psycopg.AsyncConnection.connect(get_settings().database_url, connect_timeout=15) as c:
        me, first = await demo_pack.presenter(c, args.presenter)
        now = await demo_pack.current(c, me)
        print("Now:" if now else "Now: no connections with demo students.")
        for name, status in now:
            print(f"  {name:<16} {status}")
        if not args.empty:
            print("Starting pack:")
            for s in demo_pack.BASELINE:
                print(f"  {s.slug:<16} {s.course}  {'accepted' if s.accepted else 'waiting for you'}")
        if not args.yes:
            print("Dry run. Re-run with --yes.")
            return 0
        removed, created = await demo_pack.reset(c, me, first, empty=args.empty)
        await c.commit()
        print(f"Removed {removed}, created {created}.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
