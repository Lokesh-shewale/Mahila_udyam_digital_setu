import os
from dotenv import load_dotenv
from sarvamai import SarvamAI

load_dotenv()

api_key = os.getenv("SARVAM_API_KEY")

if not api_key:
    print("FAILED: API key not found in .env")
    raise SystemExit(1)

print("=== RUNNING test_sarvam_tokens.py ===")
print("API key loaded: Yes")


def print_token_usage(response):
    """Print token usage, including reasoning tokens if present."""
    usage = getattr(response, "usage", None)
    if not usage:
        print("Token usage: not returned")
        return

    print("Prompt tokens:", getattr(usage, "prompt_tokens", "n/a"))
    print("Completion tokens:", getattr(usage, "completion_tokens", "n/a"))
    print("Total tokens:", getattr(usage, "total_tokens", "n/a"))

    details = getattr(usage, "completion_tokens_details", None)
    if details:
        print("Reasoning tokens:", getattr(details, "reasoning_tokens", "n/a"))


def ask(client, prompt, max_tokens=1000, reasoning_effort=None, max_retries=2):
    """
    Send a prompt. If the output is cut off (finish_reason == 'length'),
    retry with double the max_tokens, up to max_retries times.
    """
    for attempt in range(max_retries + 1):
        print(f"\nAttempt {attempt + 1}: max_tokens={max_tokens}, "
              f"reasoning_effort={reasoning_effort}")

        response = client.chat.completions(
            model="sarvam-105b",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens,
            reasoning_effort=reasoning_effort,
        )

        choice = response.choices[0]
        print("Finish reason:", choice.finish_reason)
        print_token_usage(response)

        if choice.message.content:
            return choice.message.content.strip()

        if choice.finish_reason == "length":
            max_tokens *= 2
            print("Output was cut off. Retrying with more tokens...")
            continue

        # Empty for some other reason: stop and show the raw response
        print("Empty reply. Full response:")
        print(response.model_dump_json(indent=2))
        return None

    print("Still empty after retries. Try a larger max_tokens.")
    return None


try:
    client = SarvamAI(api_subscription_key=api_key)
    print("Sending request to Sarvam AI...")

    reply = ask(client, "Say hello in one short sentence.")

    if reply:
        print("\nSUCCESS")
        print("AI reply:", reply)
    else:
        print("\nNo reply received.")

except Exception as e:
    print("\nAPI request failed.")
    print("Error type:", type(e).__name__)
    print("Error details:", str(e))