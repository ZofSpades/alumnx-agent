"""Central config. Reads .env; never prints secrets."""

import os
from datetime import date, datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

# --- models ---
# Smoke test (30 Dec 2026): gemini-3.1-flash-lite matched gemini-3.6-flash on all
# smoke-test steps at ~1/6 the cost. So 3.1 Flash-Lite is the default for every step.
# Set MODEL_BIG=gemini-3.6-flash to send hard tasks to the stronger model again.
MODEL_SMALL = os.getenv("MODEL_SMALL", "gemini-3.1-flash-lite")
MODEL_BIG = os.getenv("MODEL_BIG", "gemini-3.1-flash-lite")
MODEL_EMBED = os.getenv("MODEL_EMBED", "gemini-embedding-2")

# Set USE_BIG_MODEL=false to force all tasks to MODEL_SMALL.
USE_BIG_MODEL = os.getenv("USE_BIG_MODEL", "true").lower() in ("1", "true", "yes")

# --- retrieval ---
EMBED_DIM = 1536
TOP_K = int(os.getenv("TOP_K", "4"))
T_NONE = float(os.getenv("T_NONE", "0.62"))
CHUNK_MIN_CHARS = 200    # under 50 tokens -> merge with next section
CHUNK_TARGET_CHARS = 1600  # ~400 tokens
CHUNK_MIN_SPLIT_CHARS = 1200  # ~300 tokens
CHUNK_OVERLAP_CHARS = 200  # ~50 tokens

# --- app ---
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://alumnx:alumnx@localhost:5433/alumnx")
ALUMNX_MCP_URL = os.getenv("ALUMNX_MCP_URL", "").strip()
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "alumnx-admin-local")
MAX_RESUME_BYTES = 5 * 1024 * 1024
USD_INR = 90.0

# --- list-price table, USD per 1M tokens ---
# Gemini API pricing page, 30 Dec 2026. 3.6 Flash is half price until 31 Dec 2026.
MODEL_PRICES = {
    "gemini-3.1-flash-lite": {"in": 0.25, "out": 1.50},
    "gemini-3.5-flash-lite": {"in": 0.30, "out": 2.50},
    "gemini-3.6-flash": {"in": 1.50, "out": 7.50},
    "gemini-3.6-flash-promo": {"in": 0.75, "out": 3.75},  # until 31 Dec 2026
    "gemini-4-hydrogen": {"in": 1.50, "out": 7.50},  # fallback price; not used by default
    "gemini-embedding-2": {"in": 0.20, "out": 0.0},
    "gemini-embedding-001": {"in": 0.15, "out": 0.0},
}
PROMO_LAST_DAY = date(2026, 12, 31)


def price_for(model: str, when: datetime | None = None) -> dict:
    when = when or datetime.now(timezone.utc)
    if model == "gemini-3.6-flash" and when.date() <= PROMO_LAST_DAY:
        return MODEL_PRICES["gemini-3.6-flash-promo"]
    return MODEL_PRICES.get(model, {"in": 0.0, "out": 0.0})


def big_model() -> str:
    return MODEL_BIG if USE_BIG_MODEL else MODEL_SMALL
