import os
import sys
import json
import sqlite3
import statistics
import urllib.request

from pathlib import Path
from contextlib import closing
from market_tools import get_competitor_prices

MODEL = "claude-haiku-5-5"
MAX_CALLS = 4
PREMIUM_THRESHOLD = 50

DB = Path(__file__).resolve().parent / "data/airbnb.db"


# 1. New analytical tool
def get_peer_distribution(listing_id):

    with closing(sqlite3.connect(
        DB.as_uri() + "?mode=ro", uri=True
    )) as conn:

        listing = conn.execute("""
            SELECT neighbourhood, room_type,
                   accommodates, price
            FROM listings
            WHERE listing_id = ?
        """, (listing_id,)).fetchone()

        if not listing:
            raise ValueError("Listing not found")

        location, room, guests, price = listing

        if price is None or price <= 0:
            raise ValueError("No valid listing price")

        rows = conn.execute("""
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

    prices = [r[0] for r in rows]

    if len(prices) < 5:
        raise ValueError("Insufficient comparables")

    quartiles = statistics.quantiles(
        prices, n=4, method="inclusive"
    )

    percentile = (
        sum(p <= price for p in prices)
        / len(prices) * 100
    )

    return {
        "listing_id": listing_id,
        "competitor_count": len(prices),
        "p25": round(quartiles[0], 2),
        "median": round(quartiles[1], 2),
        "p75": round(quartiles[2], 2),
        "price_percentile": round(percentile, 2),
        "competitors_priced_higher": sum(
            p > price for p in prices
        )
    }


# 2. Reusable Claude API function
def call_claude(messages, tools):

    payload = {
        "model": MODEL,
        "max_tokens": 500,
        "thinking": {"type": "disabled"},
        "system": (
            "You are a marketplace pricing analyst. "
            "Call get_benchmark first. "
            "If the price premium is 50% or higher, "
            "also call get_peer_distribution. "
            "Do not repeat successful tools. "
            "Use only observed facts. "
            "These are historical advertised prices, "
            "not actual booking transactions. "
            "Do not infer occupancy or revenue. "
            "Explain findings, limitations and "
            "the next investigation in under 150 words."
        ),
        "messages": messages,
        "tools": tools
    }

    request = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "x-api-key": os.environ["ANTHROPIC_API_KEY"],
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        },
        method="POST"
    )

    with urllib.request.urlopen(
        request, timeout=30
    ) as response:
        return json.loads(response.read())


# 3. Agent execution
def run_agent(listing_id):

    registry = {
        "get_benchmark":
            lambda: get_competitor_prices(listing_id),

        "get_peer_distribution":
            lambda: get_peer_distribution(listing_id)
    }

    descriptions = {
        "get_benchmark":
            "Retrieve the subject property's price "
            "and comparable market benchmarks.",

        "get_peer_distribution":
            "Retrieve competitor price quartiles "
            "and the subject property's percentile."
    }

    tools = [
        {
            "name": name,
            "description": descriptions[name],
            "input_schema": {
                "type": "object",
                "properties": {},
                "additionalProperties": False
            }
        }
        for name in registry
    ]

    messages = [{
        "role": "user",
        "content": f"Investigate listing {listing_id}."
    }]

    observations = {}
    total_input = 0
    total_output = 0

    for iteration in range(MAX_CALLS):

        print(f"\n--- ITERATION {iteration + 1} ---")

        response = call_claude(messages, tools)

        usage = response["usage"]

        total_input += usage["input_tokens"]
        total_output += usage["output_tokens"]

        stop = response["stop_reason"]

        if stop == "end_turn":

            benchmark = observations.get("get_benchmark")
            premium = (
                benchmark.get("price_premium_pct")
                if benchmark else None
            )

            complete = (
                premium is not None
                and (
                    premium < PREMIUM_THRESHOLD
                    or "get_peer_distribution" in observations
                )
            )

            if complete:
                print("\n--- AGENT ASSESSMENT ---")

                for block in response["content"]:
                    if block["type"] == "text":
                        print(block["text"])
            else:
                print("Incomplete: required evidence missing.")

            break

        if stop != "tool_use":
            print("Unexpected stop:", stop)
            break

        messages.append({
            "role": "assistant",
            "content": response["content"]
        })

        results = []

        for block in response["content"]:

            if block["type"] != "tool_use":
                continue

            name = block["name"]
            print("Selected tool:", name)

            result = {
                "type": "tool_result",
                "tool_use_id": block["id"]
            }

            try:
                if name not in registry or block["input"]:
                    raise ValueError("Invalid tool request")

                if name not in observations:
                    observations[name] = registry[name]()

                output = observations[name]

                print(json.dumps(output, indent=2))

                result["content"] = json.dumps(output)

            except (ValueError, TypeError, sqlite3.Error) as e:
                result["content"] = str(e)
                result["is_error"] = True

            results.append(result)

        messages.append({
            "role": "user",
            "content": results
        })

    else:
        print("Agent reached its maximum API calls.")

    print("\n--- VERIFIED TOOL OUTPUTS ---")
    print(json.dumps(observations, indent=2))

    print("\n--- TOTAL USAGE ---")
    print("Input tokens:", total_input)
    print("Output tokens:", total_output)


if __name__ == "__main__":
    run_agent(int(sys.argv[1]))

