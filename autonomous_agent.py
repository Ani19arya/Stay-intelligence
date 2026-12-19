import os
import json
import urllib.request

from pricing import recommend_price

MODEL = "claude-haiku-5-5"
MAX_ITERATIONS = 6

total_cost = 0
observations = {}

# ---------------------------------
# 1. Tools: simulated environment
# ---------------------------------

def get_booking_history():
    return {
        "current_price": 150,
        "occupancy": 0.40,
        "days_until_checkin": 5
    }


def get_competitor_prices():
    return {
        "average_price": 140,
        "comparable_properties": 12
    }


def get_upcoming_events():
    return {
        "event": "Music festival",
        "overlaps_stay": True
    }


def calculate_price():
    required = [
        "get_booking_history",
        "get_competitor_prices",
        "get_upcoming_events"
    ]

    missing = [
        name for name in required
        if name not in observations
    ]

    if missing:
        raise ValueError(
            "Collect these tools first: "
            + ", ".join(missing)
        )

    booking = observations["get_booking_history"]
    market = observations["get_competitor_prices"]
    events = observations["get_upcoming_events"]

    baseline = recommend_price(
        booking["current_price"],
        booking["occupancy"],
        market["average_price"]
    )

    price = baseline

    # Illustrative event adjustment
    if events["overlaps_stay"]:
        price *= 1.20

    # Limit price changes to 20%
    current = booking["current_price"]
    price = max(current * 0.8,
                min(current * 1.2, price))

    return {
        "baseline_price": baseline,
        "recommended_price": round(price, 2),
        "currency": "USD",
        "method": "Illustrative pricing rules"
    }


# ---------------------------------
# 2. Tool registry
# ---------------------------------

registry = {
    "get_booking_history": get_booking_history,
    "get_competitor_prices": get_competitor_prices,
    "get_upcoming_events": get_upcoming_events,
    "calculate_price": calculate_price
}

descriptions = {
    "get_booking_history":
        "Get occupancy and current nightly price.",
    "get_competitor_prices":
        "Get comparable market prices.",
    "get_upcoming_events":
        "Check events affecting the target stay.",
    "calculate_price":
        "Calculate a price after collecting all "
        "three market and property observations."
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


# ---------------------------------
# 3. Claude API
# ---------------------------------

def call_claude(messages):
    global total_cost

    payload = {
        "model": MODEL,
        "max_tokens": 500,
        "thinking": {"type": "disabled"},
        "system": (
            "You are a rental revenue manager. "
            "Investigate bookings, competitors "
            "and events using tools. "
            "Use calculate_price before finishing. "
            "Do not repeat successful tool calls. "
            "Do not invent facts or prices. "
            "Explain your recommendation briefly. "
            "All tool data is simulated."
        ),
        "tools": tools,
        "messages": messages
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
        result = json.loads(response.read())

    usage = result["usage"]

    cost = (
        usage["input_tokens"] * 0.10
        + usage["output_tokens"] * 0.50
    ) / 1_000_000

    total_cost += cost

    print(f"API cost: ${cost:.6f}")

    return result


# ---------------------------------
# 4. Autonomous agent loop
# ---------------------------------

messages = [
    {
        "role": "user",
        "content": (
            "Investigate my property and recommend "
            "the best nightly price using the tools."
        )
    }
]

completed = False

for iteration in range(MAX_ITERATIONS):

    print(f"\n--- ITERATION {iteration + 1} ---")

    response = call_claude(messages)

    if response["stop_reason"] == "end_turn":

        if "calculate_price" in observations:
            print("\n--- FINAL RECOMMENDATION ---")

            for block in response["content"]:
                if block["type"] == "text":
                    print(block["text"])

            completed = True

        else:
            print("Incomplete: no validated price.")

        break

    if response["stop_reason"] != "tool_use":
        print("Unexpected stop:", response["stop_reason"])
        break

    messages.append({
        "role": "assistant",
        "content": response["content"]
    })

    tool_results = []

    for block in response["content"]:

        if block["type"] != "tool_use":
            continue

        name = block["name"]

        print("Tool selected:", name)

        result = {
            "type": "tool_result",
            "tool_use_id": block["id"]
        }

        try:
            if name not in registry:
                raise ValueError("Unknown tool")

            if block["input"]:
                raise ValueError("Unexpected arguments")

            if name in observations:
                output = observations[name]
                print("Reusing existing observation")
            else:
                output = registry[name]()
                observations[name] = output

            print("Observation:", output)

            result["content"] = json.dumps(output)

        except (ValueError, TypeError) as error:
            result["content"] = str(error)
            result["is_error"] = True

        tool_results.append(result)

    messages.append({
        "role": "user",
        "content": tool_results
    })

if not completed:
    print("\nAgent stopped without completing its goal.")

if "calculate_price" in observations:
    print("\nVerified Python result:")
    print(observations["calculate_price"])

print(f"\nTotal estimated cost: ${total_cost:.6f}")
