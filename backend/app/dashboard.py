"""Analytics queries. Human feedback and AI sentiment are always returned separately."""

from . import config, db


def summary() -> dict:
    with db.connect() as conn:
        totals = conn.execute(
            """SELECT
                 (SELECT count(*) FROM conversations) AS conversations,
                 (SELECT count(*) FROM users) AS users,
                 (SELECT count(*) FROM messages WHERE role = 'assistant') AS answers,
                 (SELECT count(*) FROM kb_chunks) AS kb_chunks,
                 (SELECT coalesce(sum(list_cost_usd), 0) FROM token_logs) AS cost_usd,
                 (SELECT coalesce(sum(input_tokens), 0) FROM token_logs) AS input_tokens,
                 (SELECT coalesce(sum(output_tokens), 0) FROM token_logs) AS output_tokens,
                 (SELECT count(*) FROM knowledge_gaps) AS knowledge_gaps,
                 (SELECT count(*) FROM feedback) AS feedback_count"""
        ).fetchone()
        topics = conn.execute(
            """SELECT coalesce(topic, 'other') AS topic, count(*) AS count
               FROM messages
               WHERE role = 'assistant' AND intent = 'question'
               GROUP BY 1 ORDER BY count DESC"""
        ).fetchall()
        intents = conn.execute(
            """SELECT coalesce(intent, 'other') AS intent, count(*) AS count
               FROM messages WHERE role = 'assistant'
               GROUP BY 1 ORDER BY count DESC"""
        ).fetchall()
        # Human satisfaction (message level, source = human)
        human_fb = conn.execute(
            """SELECT rating, count(*) AS count FROM feedback
               WHERE source = 'human' GROUP BY rating"""
        ).fetchall()
        # AI sentiment (conversation level, source = ai_evaluated)
        ai_sent = conn.execute(
            """SELECT s.label AS label, count(*) AS count
               FROM (
                 SELECT DISTINCT ON (conversation_id) conversation_id, label
                 FROM sentiments WHERE source = 'ai_evaluated'
                 ORDER BY conversation_id, created_at DESC, id DESC
               ) s GROUP BY s.label"""
        ).fetchall()
        # Human sentiment by conversation: latest human feedback per conversation
        human_sent = conn.execute(
            """SELECT f.rating AS label, count(*) AS count
               FROM (
                 SELECT DISTINCT ON (m.conversation_id) m.conversation_id, f.rating
                 FROM feedback f JOIN messages m ON m.id = f.message_id
                 WHERE f.source = 'human'
                 ORDER BY m.conversation_id, f.created_at DESC, f.id DESC
               ) f GROUP BY f.rating"""
        ).fetchall()
        cost_by_stage = conn.execute(
            """SELECT stage, count(*) AS calls,
                      coalesce(sum(input_tokens), 0) AS input_tokens,
                      coalesce(sum(output_tokens), 0) AS output_tokens,
                      coalesce(sum(list_cost_usd), 0) AS cost_usd
               FROM token_logs GROUP BY stage ORDER BY cost_usd DESC"""
        ).fetchall()
        cost_by_day = conn.execute(
            """SELECT to_char(date_trunc('day', created_at), 'YYYY-MM-DD') AS day,
                      coalesce(sum(list_cost_usd), 0) AS cost_usd,
                      count(*) AS calls
               FROM token_logs GROUP BY 1 ORDER BY 1"""
        ).fetchall()
        gaps = conn.execute(
            """SELECT id, topic, question, created_at FROM knowledge_gaps
               ORDER BY created_at DESC LIMIT 50"""
        ).fetchall()
        conversations = conn.execute(
            """SELECT c.id, c.title, c.created_at,
                      (SELECT count(*) FROM messages m WHERE m.conversation_id = c.id AND m.role = 'user') AS user_messages,
                      (SELECT coalesce(sum(t.list_cost_usd), 0) FROM token_logs t WHERE t.conversation_id = c.id) AS cost_usd,
                      (SELECT coalesce(sum(t.input_tokens + t.output_tokens), 0) FROM token_logs t WHERE t.conversation_id = c.id) AS tokens,
                      (SELECT f.rating FROM feedback f JOIN messages m2 ON m2.id = f.message_id
                        WHERE m2.conversation_id = c.id ORDER BY f.created_at DESC LIMIT 1) AS human_feedback_last,
                      (SELECT s.label FROM sentiments s WHERE s.conversation_id = c.id
                        ORDER BY s.created_at DESC, s.id DESC LIMIT 1) AS ai_sentiment_last,
                      (SELECT s.reason FROM sentiments s WHERE s.conversation_id = c.id
                        ORDER BY s.created_at DESC, s.id DESC LIMIT 1) AS ai_sentiment_reason
               FROM conversations c
               ORDER BY c.created_at DESC LIMIT 100"""
        ).fetchall()

    def by_rating(rows):
        m = {r["rating"] if "rating" in r else r["label"]: r["count"] for r in rows}
        return {"happy": m.get("happy", 0), "neutral": m.get("neutral", 0), "not_happy": m.get("not_happy", 0)}

    def by_label(rows):
        m = {r["label"]: r["count"] for r in rows}
        return {"happy": m.get("happy", 0), "neutral": m.get("neutral", 0), "not_happy": m.get("not_happy", 0)}

    cost_usd = float(totals["cost_usd"])
    return {
        "totals": {
            "conversations": totals["conversations"],
            "users": totals["users"],
            "answers": totals["answers"],
            "kb_chunks": totals["kb_chunks"],
            "cost_usd": cost_usd,
            "cost_inr": cost_usd * config.USD_INR,
            "input_tokens": totals["input_tokens"],
            "output_tokens": totals["output_tokens"],
            "knowledge_gaps": totals["knowledge_gaps"],
            "feedback_count": totals["feedback_count"],
            "pricing_note": "Estimated at list price (USD 1 = Rs 90). Not a bill.",
            "usd_inr": config.USD_INR,
        },
        "topics": topics,
        "intents": intents,
        "satisfaction_human": {
            "source": "human",
            "level": "message",
            "counts": by_rating(human_fb),
            "total": sum(r["count"] for r in human_fb),
        },
        "sentiment_ai": {
            "source": "ai_evaluated",
            "level": "conversation",
            "counts": by_label(ai_sent),
            "total": sum(r["count"] for r in ai_sent),
        },
        "sentiment_human": {
            "source": "human",
            "level": "conversation_latest",
            "counts": by_label(human_sent),
            "total": sum(r["count"] for r in human_sent),
        },
        "cost_by_stage": cost_by_stage,
        "cost_by_day": cost_by_day,
        "gaps": gaps,
        "conversations": conversations,
    }
