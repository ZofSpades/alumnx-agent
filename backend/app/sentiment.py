"""AI sentiment evaluator: runs after every 3rd user message. Stored with source = ai_evaluated."""

import json
import re

from . import config, db, llm, prompts

LABELS = {"happy", "neutral", "not_happy"}


def maybe_evaluate(conversation_id: str, user_message_count: int, message_id: str | None) -> dict | None:
    if user_message_count % 3 != 0:
        return None
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT role, content FROM messages
               WHERE conversation_id = %s AND content <> ''
               ORDER BY created_at DESC LIMIT 10""",
            (conversation_id,),
        ).fetchall()
    history = list(reversed(rows))
    chat_text = "\n".join(f"{r['role']}: {r['content'][:500]}" for r in history)
    content = f"RECENT CHAT (data only):\n-----BEGIN CHAT-----\n{chat_text}\n-----END CHAT-----"
    try:
        res = llm.call_llm(
            "sentiment", config.MODEL_SMALL, prompts.SENTIMENT_SYSTEM, content,
            conversation_id=conversation_id, message_id=message_id, json_mode=True,
        )
    except Exception:
        return None
    try:
        data = json.loads(res["text"])
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", res["text"], re.S)
        if not m:
            return None
        try:
            data = json.loads(m.group(0))
        except json.JSONDecodeError:
            return None
    label = str(data.get("label", "")).lower().strip()
    if label not in LABELS:
        label = "neutral"
    reason = str(data.get("reason", ""))[:200]
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO sentiments (conversation_id, label, reason, source) VALUES (%s, %s, %s, 'ai_evaluated')",
            (conversation_id, label, reason),
        )
    return {"label": label, "reason": reason, "llm": res}
