# === TEMPORARY ChatGPT connection test ===
from openai import OpenAI
import os, sys
from dotenv import load_dotenv
load_dotenv()

def test_openai_connection():
    key = os.environ.get("OPENAI_API_KEY") or os.environ.get("OPENAI_JYUTPING_API_KEY")
    if os.environ.get("APP_DEBUG"):
        which = "OPENAI_API_KEY" if os.environ.get("OPENAI_API_KEY") else ("OPENAI_JYUTPING_API_KEY" if os.environ.get("OPENAI_JYUTPING_API_KEY") else "(none)")
        print(f"[ChatGPT Test] Using env var: {which}")
    if not key:
        print("[ChatGPT Test] ❌ No API key found in environment.")
        return
    try:
        client = OpenAI(api_key=key)
        resp = client.responses.create(
            model="gpt-4.1-mini",
            input="Respond with the word 'connected' if you are online.",
            max_output_tokens=32,
        )
        text = resp.output_text.strip()
        if "connected" in text.lower():
            print("[ChatGPT Test] ✅ Connection successful — ChatGPT responded.")
        else:
            print(f"[ChatGPT Test] ⚠️ Unexpected reply: {text}")
    except Exception as e:
        print(f"[ChatGPT Test] ❌ Connection failed: {e}")

if __name__ == "__main__":
    print("Running temporary ChatGPT connection test...\n")
    test_openai_connection()