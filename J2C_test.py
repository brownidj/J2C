# J2C_test.py
"""
Simple connection test for canto_explain + OpenAI API
Ensures the key is being read from PyCharm's Run Configuration environment variables.
"""

import os
from openai import OpenAI

def main():
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("[ChatGPT Test] ❌ No API key found in environment.")
        print("[ChatGPT Test]   → Check PyCharm Run Configuration > Environment Variables")
        return

    print(f"[ChatGPT Test] ✅ Using env var: OPENAI_API_KEY")

    try:
        client = OpenAI(api_key=api_key)
        resp = client.responses.create(
            model="gpt-4.1-mini",
            input="Respond with the single word 'connected'.",
            max_output_tokens=32,
        )
        print(f"[ChatGPT Test] ✅ Response: {resp.output_text.strip()}")
    except Exception as e:
        print("[ChatGPT Test] ❌ API request failed:", e)

if __name__ == "__main__":
    main()