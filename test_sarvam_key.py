

import os
from dotenv import load_dotenv
from sarvamai import SarvamAI

load_dotenv()

api_key = os.getenv("SARVAM_API_KEY")

if not api_key:
    print("FAILED: API key not found in .env")
    raise SystemExit(1)

print("API key loaded: Yes")

try:
    client = SarvamAI(api_subscription_key=api_key)

    response = client.chat.completions(
        model="sarvam-105b",
        messages=[
            {"role": "user", "content": "Say hello"}
        ],
        max_tokens=50
    )

    print("SUCCESS: API request completed!")
    print("Full response:")
    print(response.model_dump_json(indent=2))

except Exception as e:
    print("API request failed:")
    print(e)
