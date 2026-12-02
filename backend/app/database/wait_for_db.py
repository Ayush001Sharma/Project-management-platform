"""Wait until the database accepts connections (used by the container entrypoint).

    python -m app.database.wait_for_db --timeout 60

Exits 0 once a connection succeeds, 1 if the timeout expires. The database URL is
printed with its password hidden.
"""

import argparse
import sys
import time

from sqlalchemy import create_engine, make_url, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings


def wait_for_database(url: str, timeout: float, interval: float = 1.0) -> bool:
    safe_url = make_url(url).render_as_string(hide_password=True)
    engine = create_engine(url, pool_pre_ping=True)
    deadline = time.monotonic() + timeout
    attempt = 0
    try:
        while True:
            attempt += 1
            try:
                with engine.connect() as connection:
                    connection.execute(text("SELECT 1"))
                print(f"[wait_for_db] Database is ready ({safe_url}) after {attempt} attempt(s).", flush=True)
                return True
            except SQLAlchemyError as exc:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    reason = str(getattr(exc, "orig", exc)).strip().splitlines()[0] if str(exc) else type(exc).__name__
                    print(
                        f"[wait_for_db] ERROR: database at {safe_url} did not accept connections "
                        f"within {timeout:g}s. Last error: {reason}",
                        file=sys.stderr,
                        flush=True,
                    )
                    return False
                if attempt == 1 or attempt % 5 == 0:
                    print(f"[wait_for_db] Waiting for database at {safe_url}...", flush=True)
                time.sleep(min(interval, max(remaining, 0)))
    finally:
        engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=float, default=60.0, help="seconds to wait (default 60)")
    args = parser.parse_args()
    return 0 if wait_for_database(get_settings().DATABASE_URL, args.timeout) else 1


if __name__ == "__main__":
    sys.exit(main())
