import os
import json
import urllib.request

MODEL = "claude-haiku-5-5"

payload = {
    "model": MODEL,
    "max_tokens": 300,
    "system": "You are an Airbnb revenue manager.",
    "messages": [
        {
            "role": "user",
            "content": (
                "Current price: $150. "
                "Occupancy: 40%. "
                "Competitor price: $140. "
                "What additional information do you "
                "need before changing the price? "
                "Answer in 4 short bullet points."
            )
        }
    ]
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

with urllib.request.urlopen(request, timeout=60) as response:
    result = json.loads(response.read())

for block in result["content"]:
    if block["type"] == "text":
        print(block["text"])

usage = result["usage"]

input_tokens = usage["input_tokens"]
output_tokens = usage["output_tokens"]

cost = (
    input_tokens * 0.10 +
    output_tokens * 0.50
) / 1_000_000

print("\n--- Usage ---")
print(f"Model: {MODEL}")
print(f"Input tokens: {input_tokens}")
print(f"Output tokens: {output_tokens}")
print(f"Estimated cost: ${cost:.6f}")
