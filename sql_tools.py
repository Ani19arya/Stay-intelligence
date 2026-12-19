import sqlite3
import time

from pathlib import Path
from contextlib import closing

DB = Path(__file__).resolve().parent / "data/airbnb.db"

MAX_ROWS = 30
MAX_SECONDS = 2

ALLOWED_COLUMNS = {
    "listing_id",
    "neighbourhood",
    "room_type",
    "accommodates",
    "price",
    "availability_365",
    "snapshot_date",
    ""
}

ALLOWED_FUNCTIONS = {
    "count", "avg", "sum", "min", "max",
    "round", "abs", "coalesce", "nullif",
    "lower", "upper", "length"
}


def authorize(action, arg1, arg2, db, source):

    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK

    if action == sqlite3.SQLITE_READ:
        if (
            arg1 == "listings"
            and arg2 in ALLOWED_COLUMNS
            and db == "main"
        ):
            return sqlite3.SQLITE_OK

    if action == sqlite3.SQLITE_FUNCTION:
        if (arg2 or "").lower() in ALLOWED_FUNCTIONS:
            return sqlite3.SQLITE_OK

    return sqlite3.SQLITE_DENY


def run_sql(query):

    if not isinstance(query, str):
        raise ValueError("SQL must be a string")

    if len(query) > 4000:
        raise ValueError("Query is too long")

    with closing(sqlite3.connect(
        DB.as_uri() + "?mode=ro",
        uri=True,
        timeout=2
    )) as conn:

        conn.execute("PRAGMA query_only = ON")

        conn.set_authorizer(authorize)

        deadline = time.monotonic() + MAX_SECONDS

        conn.set_progress_handler(
            lambda: int(time.monotonic() > deadline),
            1000
        )

        cursor = conn.execute(query)

        columns = [
            col[0] for col in cursor.description
        ]

        rows = cursor.fetchmany(MAX_ROWS + 1)

        return {
            "columns": columns,
            "rows": rows[:MAX_ROWS],
            "returned_rows": min(len(rows), MAX_ROWS),
            "truncated": len(rows) > MAX_ROWS
        }


if __name__ == "__main__":

    import json

    result = run_sql("""
        SELECT
            neighbourhood,
            COUNT(*) AS listings,
            ROUND(AVG(price), 2) AS avg_price
        FROM listings
        WHERE price > 0
        GROUP BY neighbourhood
        HAVING COUNT(*) >= 20
        ORDER BY avg_price DESC
        LIMIT 5
    """)

    print(json.dumps(result, indent=2))

