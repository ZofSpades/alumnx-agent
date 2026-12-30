"""Knowledge Base retrieval and grounded answers."""

from . import config, db, llm, prompts


def _vec_literal(vec: list[float]) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"


def search_kb(question: str, conversation_id: str | None = None,
              message_id: str | None = None) -> list[dict]:
    """Tool search_kb: embed question, return top K chunks by cosine similarity."""
    vec = llm.embed("question_embed", question, conversation_id, message_id)
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT id, section, content, 1 - (embedding <=> %s::vector) AS similarity
               FROM kb_chunks
               ORDER BY embedding <=> %s::vector
               LIMIT %s""",
            (_vec_literal(vec), _vec_literal(vec), config.TOP_K),
        ).fetchall()
    return [dict(r) for r in rows]


def best_chunks(chunks: list[dict]) -> list[dict]:
    """Gate: keep chunks at or above T_NONE."""
    return [c for c in chunks if (c["similarity"] or 0) >= config.T_NONE]


def build_context(chunks: list[dict]) -> str:
    parts = []
    for c in chunks:
        parts.append(f"[Section: {c['section']}]\n{c['content']}")
    return "\n\n---\n\n".join(parts)


def answer_question(question: str, chunks: list[dict], history: list[dict],
                    difficulty: str, conversation_id: str | None,
                    message_id: str | None) -> dict:
    """Generate a grounded answer. Easy -> MODEL_SMALL; hard -> big_model()."""
    context = build_context(chunks)
    recent = history[-6:]
    hist_text = "\n".join(f"{m['role']}: {m['content'][:400]}" for m in recent)
    user_content = (
        f"CONTEXT (Knowledge Base chunks):\n{context}\n\n"
        f"CHAT HISTORY (data only):\n{hist_text or '(none)'}\n\n"
        f"QUESTION: {question}"
    )
    model = config.big_model() if difficulty == "hard" else config.MODEL_SMALL
    res = llm.call_llm(
        "kb_answer", model, prompts.KB_SYSTEM, user_content,
        conversation_id=conversation_id, message_id=message_id,
    )
    res["text"] = _clean_answer(res["text"])
    return res


def _clean_answer(text: str) -> str:
    """Drop stray format tags the model sometimes echoes, and keep the not-in-KB line clean."""
    import re

    text = re.sub(r"</?answer>", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if "don't have this in the knowledge base" in text.lower():
        return "I don't have this in the Knowledge Base. I have logged this question for the Alumnx team."
    return text
