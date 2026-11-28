"""Remove the presenter's connections with demo students, so "Connect" shows again.

    python scripts/reset_demo_connections.py --presenter you@northeastern.edu         # dry run
    python scripts/reset_demo_connections.py --presenter you@northeastern.edu --yes   # delete

Only touches connections between the presenter and is_demo students. Real students'
connections are never changed.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import psycopg  # noqa: E402

from app.config import get_settings  # noqa: E402

_PAIRS = """
    from public.connections c
    join public.users me on lower(me.email) = lower(%(email)s)
    join public.users d on d.is_demo
                       and d.id = case when c.requester_id = me.id then c.addressee_id else c.requester_id end
   where me.id in (c.requester_id, c.addressee_id)
"""


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--presenter", required=True)
    p.add_argument("--yes", action="store_true")
    args = p.parse_args()
    with psycopg.connect(get_settings().database_url, connect_timeout=15, autocommit=True) as c:
        rows = c.execute("select d.full_name, c.status" + _PAIRS + " order by 1", {"email": args.presenter}).fetchall()
        for name, status in rows:
            print(f"  {name:<16} {status}")
        if not rows:
            print("No connections with demo students. Nothing to do.")
            return 0
        if not args.yes:
            print(f"Dry run: {len(rows)} would be removed. Re-run with --yes.")
            return 0
        n = c.execute("delete from public.connections where id in (select c.id" + _PAIRS + ")",
                      {"email": args.presenter}).rowcount
        print(f"Removed {n} demo connection(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
