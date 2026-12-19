import sqlite3
import statistics

DB_PATH = "data/airbnb.db"


def get_competitor_prices(listing_id):

    with sqlite3.connect(DB_PATH) as conn:

        property_data = conn.execute("""
            SELECT neighbourhood,
                   room_type,
                   accommodates,
                   price,
                   snapshot_date
            FROM listings
            WHERE listing_id = ?
        """, (listing_id,)).fetchone()

        if not property_data:
            raise ValueError("Listing not found")

        location, room, guests, price, date = property_data

        competitors = conn.execute("""
            SELECT price
            FROM listings
            WHERE neighbourhood = ?
              AND room_type = ?
              AND accommodates = ?
              AND listing_id != ?
              AND price > 0
        """, (
            location, room, guests, listing_id
        )).fetchall()

    prices = [row[0] for row in competitors]

    if len(prices) < 5:
        return {
            "listing_id": listing_id,
            "status": "insufficient_comparables",
            "competitor_count": len(prices)
        }

    median = statistics.median(prices)

    return {
        "listing_id": listing_id,
        "neighbourhood": location,
        "room_type": room,
        "accommodates": guests,
        "current_price": price,
        "competitor_count": len(prices),
        "average_price": round(
            statistics.mean(prices), 2
        ),
        "median_price": round(median, 2),
        "price_premium_pct": round(
            (price / median - 1) * 100, 2
        ) if price is not None else None,
        "snapshot_date": date,
        "currency": "USD"
    }


if __name__ == "__main__":

    import json

    with sqlite3.connect(DB_PATH) as conn:

        sample = conn.execute("""
            SELECT MIN(listing_id)
            FROM listings
            WHERE price > 0
            GROUP BY neighbourhood,
                     room_type,
                     accommodates
            HAVING COUNT(*) >= 6
            ORDER BY COUNT(*) DESC
            LIMIT 1
        """).fetchone()

    if sample:
        result = get_competitor_prices(sample[0])
        print(json.dumps(result, indent=2))
    else:
        print("No suitable listing found.")

