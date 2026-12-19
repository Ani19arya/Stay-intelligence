import csv
import gzip
import math
import sqlite3

DB_PATH = "data/airbnb.db"
CSV_PATH = "data/listings.csv.gz"


def clean_price(value):
    try:
        price = float(
            value.replace("$", "").replace(",", "")
        )

        if math.isfinite(price) and price > 0:
            return price

    except (ValueError, AttributeError):
        pass

    return None


with sqlite3.connect(DB_PATH) as conn:

    conn.execute("DROP TABLE IF EXISTS listings")

    conn.execute("""
        CREATE TABLE listings (
            listing_id INTEGER PRIMARY KEY,
            neighbourhood TEXT,
            room_type TEXT,
            accommodates INTEGER,
            price REAL,
            availability_365 INTEGER,
            snapshot_date TEXT
        )
    """)

    rows = []

    with gzip.open(
        CSV_PATH, "rt", encoding="utf-8",
        newline=""
    ) as f:

        reader = csv.DictReader(f)

        for row in reader:
            rows.append((
                int(row["id"]),
                row["neighbourhood_cleansed"],
                row["room_type"],
                int(row["accommodates"] or 0),
                clean_price(row["price"]),
                int(row["availability_365"])
                if row["availability_365"] else None,
                row["last_scraped"]
            ))

    conn.executemany("""
        INSERT INTO listings
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, rows)

    conn.execute("""
        CREATE INDEX idx_comparables
        ON listings (
            neighbourhood,
            room_type,
            accommodates
        )
    """)

    total, priced = conn.execute("""
        SELECT COUNT(*), COUNT(price)
        FROM listings
    """).fetchone()

    print("Database created successfully.")
    print("Total listings:", total)
    print("Listings with valid prices:", priced)
    print("Listings without valid prices:", total-priced)

    print("\nSnapshot dates:")

    for row in conn.execute("""
        SELECT snapshot_date, COUNT(*)
        FROM listings
        GROUP BY snapshot_date
    """):
        print(row)

