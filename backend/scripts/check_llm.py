import asyncio
import sys

sys.path.insert(0, ".")

from app.services.llm import chat_json  # noqa: E402

msgs = [
    {"role": "system", "content": "You output JSON only."},
    {"role": "user", "content": 'Return this json: {"ok": true}'},
]
try:
    print("LLM ok:", asyncio.run(chat_json(msgs)))
except Exception as e:  # noqa: BLE001
    print("LLM failed:", type(e).__name__, str(e)[:200])
