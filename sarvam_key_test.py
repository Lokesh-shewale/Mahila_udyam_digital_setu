
import os
from dotenv import load_dotenv
from sarvamai import SarvamAI

# Load environment variables from .env
load_dotenv()

api_key = os.getenv("SARVAM_API_KEY")

if not api_key:
    print("FAILED: API key not found in .env")
    raise SystemExit(1)

print("API key loaded: Yes")

try:
    client = SarvamAI(api_subscription_key=api_key)

    print("Sending request to Sarvam AI...")

    response = client.chat.completions(
        model="sarvam-105b",
        messages=[
            {"role": "user", "content": "Say hello in one short sentence."}
        ],
        max_tokens=1000,
        reasoning_effort=None,  # disables thinking -> fastest, no tokens wasted on reasoning
    )

    choice = response.choices[0]
    message = choice.message

    print("\nSUCCESS: API request completed!")
    print("Model:", response.model)
    print("Finish reason:", choice.finish_reason)

    if response.usage:
        print("Tokens used:", response.usage.total_tokens)

    if message.content:
        print("AI reply:", message.content.strip())
    else:
        print("AI reply is empty or None.")
        if choice.finish_reason == "length":
            print("The output was cut off by max_tokens. Increase max_tokens.")
        print("\nFull response:")
        print(response.model_dump_json(indent=2))

except Exception as e:
    print("\nAPI request failed.")
    print("Error type:", type(e).__name__)
    print("Error details:", str(e))