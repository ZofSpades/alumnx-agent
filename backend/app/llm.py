"""One wrapper for every Gemini call: retries, token counts, list-price cost, logging."""

import math
import time
from functools import lru_cache

from google import genai
from google.genai import types

from . import config
from .db import connect, log_error

RETRIES = 2
RETRY_DELAY_S = 2.0


@lru_cache(maxsize=1)
def client() -> genai.Client:
    return genai.Client(
        api_key=config_required("GEMINI_FDE_TALENT_HUNT_KEY"),
        http_options={"base_url": config_required("GEMINI_BASE_URL")},
    )


def config_required(name: str) -> str:
    import os

    val = os.getenv(name)
    if not val:
        raise RuntimeError(f"Missing env var {name}")
    return val


def _cost(model: str, input_tokens: int, output_tokens: int) -> float:
    p = config.price_for(model)
    return (input_tokens * p["in"] + output_tokens * p["out"]) / 1_000_000


def record_tokens(stage: str, model: str, input_tokens: int, output_tokens: int,
                  conversation_id: str | None, message_id: str | None) -> float:
    cost = _cost(model, input_tokens, output_tokens)
    try:
        with connect() as conn:
            conn.execute(
                """INSERT INTO token_logs
                   (conversation_id, message_id, stage, model, input_tokens, output_tokens, list_cost_usd)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (conversation_id, message_id, stage, model, input_tokens, output_tokens, cost),
            )
    except Exception as e:  # never break an answer because logging failed
        log_error("token_log", str(e))
    return cost


def call_llm(stage: str, model: str, system_instruction: str, contents,
             conversation_id: str | None = None, message_id: str | None = None,
             json_mode: bool = False, temperature: float = 0.2) -> dict:
    """Call generate_content with retries. Returns text, tokens, cost and latency."""
    cfg = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=temperature,
        # JSON tasks need room for thinking tokens plus the JSON (proxy cap is 4096).
        max_output_tokens=4096 if json_mode else 1024,
        response_mime_type="application/json" if json_mode else None,
    )
    last_err = None
    t0 = time.time()
    for attempt in range(RETRIES + 1):
        try:
            resp = client().models.generate_content(model=model, contents=contents, config=cfg)
            um = resp.usage_metadata
            in_tok = int(getattr(um, "prompt_token_count", 0) or 0)
            out_tok = int(getattr(um, "candidates_token_count", 0) or 0) + int(
                getattr(um, "thoughts_token_count", 0) or 0
            )
            cost = record_tokens(stage, model, in_tok, out_tok, conversation_id, message_id)
            return {
                "text": (resp.text or "").strip(),
                "model": model,
                "stage": stage,
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "cost_usd": cost,
                "latency_ms": int((time.time() - t0) * 1000),
            }
        except Exception as e:
            last_err = e
            if attempt < RETRIES:
                time.sleep(RETRY_DELAY_S * (attempt + 1))
    log_error(stage, f"{type(last_err).__name__}: {last_err}")
    raise RuntimeError(f"LLM call failed at stage {stage}") from last_err


def embed(stage: str, text: str, conversation_id: str | None = None,
          message_id: str | None = None) -> list[float]:
    """Embed one text with gemini-embedding-2 (one text per call)."""
    last_err = None
    for attempt in range(RETRIES + 1):
        try:
            resp = client().models.embed_content(
                model=config.MODEL_EMBED,
                contents=text,
                config=types.EmbedContentConfig(output_dimensionality=config.EMBED_DIM),
            )
            vec = resp.embeddings[0].values
            # The SDK does not return token usage for embeddings; estimate from text length.
            tokens = max(1, math.ceil(len(text) / 4))
            record_tokens(stage, config.MODEL_EMBED, tokens, 0, conversation_id, message_id)
            return list(vec)
        except Exception as e:
            last_err = e
            if attempt < RETRIES:
                time.sleep(RETRY_DELAY_S * (attempt + 1))
    log_error(stage, f"{type(last_err).__name__}: {last_err}")
    raise RuntimeError(f"Embedding failed at stage {stage}") from last_err
