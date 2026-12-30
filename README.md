# Alumnx Assistant

WhatsApp-style help agent for Alumnx AI Labs, built for the FDE Talent Hunt (Scopes 1, 2 and 3).

- **Scope 1:** Knowledge Base chat with section citations, per-answer token counts and list-price cost, and persistent memory (Postgres).
- **Scope 2:** Resume upload (PDF / DOCX), phone and email redaction, profile extraction, Alumnx Jobs MCP search (`search_jobs_by_resume`, `search_jobs_by_keyword` only) and LLM job ranking.
- **Scope 3:** Analytics dashboard with Happy / Neutral / Not happy feedback (human provided), AI sentiment (evaluated, every 3rd user message), knowledge gaps, topics, tokens and cost.

The plan and flowcharts were sent to Alumnx in the earlier architecture submission. They are not in this repo.

## Live app

| What | URL |
|---|---|
| Chat app | https://alumnx-agent-psi.vercel.app/ |
| Test account (one click) | https://alumnx-agent-psi.vercel.app/login |
| Analytics dashboard | https://alumnx-agent-psi.vercel.app/dashboard (needs `ADMIN_TOKEN`) |
| Backend health | https://alumnx-assistant-api.onrender.com/api/health |

The backend runs on Render (free plan, it sleeps after about 15 minutes of no traffic and needs 30-60 s to wake). The frontend runs on Vercel and proxies `/api/*` to Render. The database is Render Postgres 17 with pgvector and the 45 KB chunks loaded.

## Stack

| Layer | Choice |
|---|---|
| Frontend | Next.js 16 (App Router) + plain CSS, `frontend/` |
| Backend | FastAPI (Python 3.12), `backend/` |
| Database | Postgres 17 + pgvector (Docker locally), tables for chats, messages, feedback, sentiment, token logs, gaps, KB chunks, resumes, job matches, errors |
| Models | `gemini-3.1-flash-lite` for every step (after the smoke test below); `gemini-3.6-flash` stays as a config option (`MODEL_BIG`); `gemini-3.8-flash` from the original plan is not on the Alumnx key; embeddings `gemini-embedding-2` (1,536 dims) |
| Jobs | Alumnx Jobs MCP personal link (`ALUMNX_MCP_URL`), streamable HTTP, allow-list only |

## What changed from the review email

- The Alumnx Gemini key is a proxy with this base URL: `https://fde-talent-hunt-geminikeys.onrender.com`. The SDK must set it.
- The key supports `gemini-3.1-flash-lite`, `gemini-3.5-flash-lite`, `gemini-3.6-flash`, `gemini-4-hydrogen` and the embedding models. `gemini-3.8-flash` returns "Unknown model". `gemini-3.6-flash` stays as the strong option for hard steps (`MODEL_BIG`). It costs $0.75 / $3.75 per 1M tokens until 31 Dec 2026, and $1.50 / $7.50 from 1 Jan 2027.
- Per Vijender's instruction, the three hard steps were tested on `gemini-3.1-flash-lite` first. See "Smoke test" below.

## Run locally (Windows, Git Bash)

Prereqs: Docker Desktop, Python 3.12, Node 24.

```bash
# 1. Postgres + pgvector
docker run -d --name alumnx-pg -e POSTGRES_USER=alumnx -e POSTGRES_PASSWORD=alumnx \
  -e POSTGRES_DB=alumnx -p 5433:5432 pgvector/pgvector:pg17

# 2. Config (copy the example, fill the key and the MCP link)
cd alumnx-agent
cp .env.example .env

# 3. Backend
cd backend
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements.txt
./.venv/Scripts/python.exe -m app.kb_ingest data/kb.docx --embed   # one-time KB ingest (~5-7 min: 45 chunks, 2.2 s pause per call)
./.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 4. Frontend (new terminal)
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:3000 for the chat, http://127.0.0.1:3000/login for the one-click test account, http://127.0.0.1:3000/dashboard for analytics (admin token = `ADMIN_TOKEN` in `.env`).

The frontend proxies `/api/*` to the backend (rewrite in `frontend/next.config.mjs`, target `BACKEND_URL`, default `http://127.0.0.1:8000`). So the session cookie is first-party and CORS is not needed.

## Deploy (Render + Vercel)

`render.yaml` at the repo root defines the backend web service and a Postgres 17 database (pgvector is enabled by `CREATE EXTENSION vector` on startup).

1. Push this `alumnx-agent` folder to a GitHub repo (only this folder).
2. Render: **New → Blueprint**, pick the repo. Render creates `alumnx-assistant-db` and `alumnx-assistant-api`.
3. In the web service **Environment**, set the secret values: `GEMINI_FDE_TALENT_HUNT_KEY`, `ALUMNX_MCP_URL`, `ADMIN_TOKEN` (and `FRONTEND_ORIGIN` = your Vercel URL).
4. Fill the KB in the Render database. Copy the database's **External Database URL**, then from `backend/` locally:

   ```bash
   DATABASE_URL="postgresql://..." ./.venv/Scripts/python.exe -m app.kb_ingest data/kb.docx --embed
   ```

5. Vercel: **New Project → Import** the same repo, set **Root Directory** = `frontend`, add env var `BACKEND_URL` = the Render service URL (for example `https://alumnx-assistant-api.onrender.com`), deploy.
6. Open the Vercel URL, then `/login` for the one-click test account, then `/dashboard` with the admin token.

Notes: Render free web services sleep after about 15 minutes and take 30-60 s to wake. Open `/api/health` before the demo or review. The external database URL and all keys stay in env vars only. Render free Postgres databases expire after 30 days, so the free live database will be removed around 29 Jan 2027 (created 30 Dec 2026); re-create it and run the KB ingest again to keep the demo alive after that.

## Environment variables

| Name | Purpose |
|---|---|
| `GEMINI_FDE_TALENT_HUNT_KEY` | Alumnx Gemini proxy key. Server-side only. |
| `GEMINI_BASE_URL` | `https://fde-talent-hunt-geminikeys.onrender.com` |
| `MODEL_SMALL` / `MODEL_BIG` / `MODEL_EMBED` | Default `gemini-3.1-flash-lite`, `gemini-3.1-flash-lite`, `gemini-embedding-2`. Set `MODEL_BIG=gemini-3.6-flash` to send hard steps to the stronger model. |
| `USE_BIG_MODEL` | `false` sends hard steps to `MODEL_SMALL` (used for the A/B smoke test) |
| `DATABASE_URL` | Postgres DSN |
| `ALUMNX_MCP_URL` | Personal Alumnx Jobs MCP link. Server-side only. Never committed. |
| `ADMIN_TOKEN` | Dashboard token |
| `FRONTEND_ORIGIN` | CORS origin of the frontend |
| `T_NONE` | No-answer gate for KB similarity (default 0.62) |
| `TOP_K` | Chunks retrieved (default 4) |

`.env` is in `.gitignore`. No secret is in code, logs or the repo.

## How it works (short)

1. **Router** (`gemini-3.1-flash-lite`): labels each message `question` / `job_search` / `smalltalk`, adds `topic` (fees, courses, cohort_dates, founders, placement, other), `difficulty` (easy/hard) and a prompt-injection flag.
2. **Knowledge question:** `search_kb` embeds the question (`gemini-embedding-2`, 1,536 dims) and gets the top 4 chunks by cosine distance from pgvector (HNSW). If the best chunk is below `T_NONE`, the agent replies "not in Knowledge Base" and `log_knowledge_gap` saves the question. Otherwise the answer comes only from the retrieved chunks with `[Section: ...]` citations. Easy -> `gemini-3.1-flash-lite`; hard (router says hard, or 2+ chunks pass and the best is below 0.75) -> `MODEL_BIG`.
3. **Resume upload:** `parse_resume` checks type (PDF/DOCX) and size (5 MB), extracts text (PyMuPDF / python-docx), rejects scanned PDFs, redacts phone and email. `resume_extract` returns strict JSON profile. Then MCP `search_jobs_by_resume`, then `rank_jobs` (fit score, matched + missing skills, learn next, reason; `MODEL_BIG`). Keyword job search uses MCP `search_jobs_by_keyword` + `rank_jobs` on `gemini-3.1-flash-lite`. `post_job` is blocked by the allow-list in `app/mcp_client.py`.
4. **Feedback + sentiment:** Happy / Neutral / Not happy is stored per message with `source = human`. The sentiment evaluator runs after every 3rd user message and stores per conversation with `source = ai_evaluated`. The dashboard always shows the two sources separately.
5. **Cost tracking:** one wrapper (`app/llm.py`) logs every LLM and embedding call: model, stage, input tokens, output tokens (thinking tokens included), USD at list price. Embedding tokens are estimated from text length because the SDK does not return them. The UI labels all costs "estimated at list price".
6. **Agent trace:** each answer stores `trace_json` on the message: steps, models, chunks, tokens and cost. The chat has an "Agent trace" toggle.

## KB ingest and chunking

`backend/app/kb_ingest.py` converts the Google Doc (DOCX export at `backend/data/kb.docx`) to markdown, keeps H1–H3 headings and tables, then chunks by lowest-level heading (section path prefix kept). Target 300–400 tokens (~1,200–1,600 chars); longer sections split at paragraph boundaries with ~50-token overlap; tables stay whole; sections under 50 tokens merge with the next sibling and keep both names in the path. 45 chunks were produced.

## Smoke test

Run against a live API (`python tests/smoke.py` from `backend/`, or `python tests/test_jobs_flow.py` for the keyword job search):

- 6 KB questions (fees, cohort date, founder, plan comparison, mentorship audience, one question not in the KB)
- one made-up resume (DOCX) and one scanned-style PDF (no text)
- one small-talk turn

Results are written below after each run.

Both runs used the same 6 KB questions, the same made-up resume and the same MCP jobs board. Run 1 sent the hard steps to `gemini-3.6-flash`. Run 2 sent every step to `gemini-3.1-flash-lite`.

| Check | Run 1: 3.1 Flash-Lite + 3.6 Flash | Run 2: 3.1 Flash-Lite only |
|---|---|---|
| Fees (Standard / Placement Support) | Correct: Rs 20,060 / Rs 25,000 | Correct: same |
| Cohort date (18 Jan - 26 Feb 2027, 6 weeks) | Correct | Correct |
| Founder (Vijender Pochampally) | Correct | Correct |
| Compare Standard vs Placement Support | Brief, 2 lines | Full list of differences, same facts |
| Mentorship audience (senior professionals) | Correct | Correct |
| Not in KB (EMI question) | Refused, gap logged after fix | Refused, gap logged |
| Resume profile JSON | Correct | Correct |
| Job ranking (10 jobs, fit score, missing skills, reason) | Good; top: DataBeat 85, Heizen 82 | Good; top: DataBeat 90, avdux 85, Heizen 80 |
| Scanned PDF error | Correct | Correct |
| Hard KB question cost | Rs 0.45 | Rs 0.075 |
| Resume + jobs cost | Rs 1.26 | Rs 0.20 |
| Gap question cost | Rs 0.27 | Rs 0.05 |

Result: `gemini-3.1-flash-lite` matched `gemini-3.6-flash` on every smoke-test check at about 1/6 the cost. So all steps now default to `gemini-3.1-flash-lite` (`MODEL_BIG=gemini-3.1-flash-lite`). To use the stronger model on the hard steps again, set `MODEL_BIG=gemini-3.6-flash` in `.env`; no code change is needed. This follows Vijender's instruction to keep 3.6 Flash only if the results show it is needed.

Note: 3.6 Flash uses large thinking-token counts (about 500-1,000 extra output tokens per call), which is why its cost is much higher.

## Security

- Keys and the MCP link only in env vars; `.env` ignored by git; the video must not show terminal or env output.
- Prompts state that KB chunks, chat history and resume text are data, not instructions. The answer LLM cannot call tools; the orchestrator picks tools from the router label. Resume text never triggers a tool call.
- MCP allow-list: only `search_jobs_by_resume` and `search_jobs_by_keyword`. `post_job` raises an error before any request is sent.
- The dashboard admin token stays in page memory only. It is not saved in the browser, and leaving the dashboard asks for it again.
- Resumes are parsed on the server, redacted before LLM use or storage, and test resumes are only made-up.
- The Alumnx key proxy logs requests for organisers; do not send personal data.

## Limits and left out of v1

- OCR for scanned PDFs is not included; the agent asks for a text PDF or DOCX.
- Embedding tokens are estimates.
- Sentiment runs every 3rd user message (one point per conversation every three messages).
- No email login, no eval framework, no grounded-answer check (as planned).
