import os
import json
import urllib.request

from pricing import recommend_price

MODEL = "claude-haiku-5-5"

# 1. Define the tool
tools = [
    {
        "name": "recommend_price",
        "description": (
            "Calculate the recommended nightly rental "
            "price using the pricing engine."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "current_price": {"type": "number"},
                "occupancy": {
                    "type": "number",
                    "description": "Fraction between 0 and 1"
                },
                "competitor_price": {"type": "number"}
            },
            "required": [
                "current_price",
                "occupancy",
                "competitor_price"
            ]
        }
    }
]

total_cost = 0

# 2. Create a reusable API function
def call_claude(messages, tool_choice):
    global total_cost

    payload = {
        "model": MODEL,
        "max_tokens": 300,
        "thinking": {"type": "disabled"},
        "system": (
            "You are a revenue manager. "
            "Use the pricing tool for calculations. "
            "Do not invent missing data. "
            "Explain results in two short sentences."
        ),
        "tools": tools,
        "tool_choice": {"type": tool_choice},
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

    with urllib.request.urlopen(request, timeout=60) as r:
        result = json.loads(r.read())

    usage = result["usage"]

    cost = (
        usage["input_tokens"] * 0.10 +
        usage["output_tokens"] * 0.50
    ) / 1_000_000

    total_cost += cost

    print(f"API call cost: ${cost:.6f}")

    return result


# 3. Send the initial request
messages = [
    {
        "role": "user",
        "content": (
            "My nightly price is $150. "
            "Occupancy is 40%. "
            "Competitor price is $140. "
            "Recommend a price using the pricing tool."
        )
    }
]

print("\n--- STEP 1: ASK CLAUDE ---")
response = call_claude(messages, "auto")

print(json.dumps(response["content"], indent=2))

# 4. Find tool requests
tool_calls = [
    block for block in response["content"]
    if block["type"] == "tool_use"
]

if not tool_calls or response["stop_reason"] != "tool_use":
    raise SystemExit("No complete tool request received.")

messages.append({
    "role": "assistant",
    "content": response["content"]
})

results = []

# 5. Execute the requested tools
for tool in tool_calls:

    print("\n--- STEP 2: EXECUTE TOOL ---")
    print("Tool:", tool["name"])
    print("Arguments:", tool["input"])

    result = {
        "type": "tool_result",
        "tool_use_id": tool["id"]
    }

    try:
        if tool["name"] != "recommend_price":
            raise ValueError("Unknown tool")

        price = recommend_price(**tool["input"])

        result["content"] = json.dumps({
            "recommended_price": price,
            "currency": "USD"
        })

        print("Python result:", price)

    except (TypeError, ValueError) as error:
        result["content"] = str(error)
        result["is_error"] = True

    results.append(result)

# 6. Return tool results to Claude
messages.append({
    "role": "user",
    "content": results
})

print("\n--- STEP 3: FINAL RESPONSE ---")

final = call_claude(messages, "none")

for block in final["content"]:
    if block["type"] == "text":
        print(block["text"])

print("Stop reason:", final["stop_reason"])
print(f"\nTotal estimated cost: ${total_cost:.6f}")
