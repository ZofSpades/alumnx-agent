"""FastAPI app: chat, resume upload, feedback, dashboard."""

import os
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from . import config, dashboard, db, orchestrator

COOKIE = "alumnx_uid"
TEST_USER = "test-reviewer"
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() in ("1", "true", "yes")
COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Alumnx Assistant API", lifespan=lifespan)
origins = [o.strip() for o in config.FRONTEND_ORIGIN.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _set_cookie(response: Response, uid: str) -> None:
    response.set_cookie(
        key=COOKIE, value=uid, httponly=True, samesite=COOKIE_SAMESITE,
        secure=COOKIE_SECURE, max_age=60 * 60 * 24 * 365, path="/",
    )


def current_user(request: Request, response: Response) -> str:
    uid = request.cookies.get(COOKIE)
    if not uid:
        uid = "u-" + uuid.uuid4().hex[:16]
        _set_cookie(response, uid)
    with db.connect() as conn:
        db.ensure_user(conn, uid)
    return uid


def require_admin(x_admin_token: str | None = Header(default=None), token: str | None = None) -> None:
    given = x_admin_token or token or ""
    if given != config.ADMIN_TOKEN:
        raise HTTPException(status_code=401, detail="Admin token required")


class MessageIn(BaseModel):
    text: str


class FeedbackIn(BaseModel):
    rating: str


@app.get("/api/health")
def health():
    with db.connect() as conn:
        chunks = conn.execute("SELECT count(*) AS n FROM kb_chunks").fetchone()["n"]
    return {
        "ok": True,
        "kb_chunks": chunks,
        "models": {"small": config.MODEL_SMALL, "big": config.MODEL_BIG, "embed": config.MODEL_EMBED},
        "use_big_model": config.USE_BIG_MODEL,
    }


@app.get("/api/session")
def session(user: str = Depends(current_user)):
    return {"user_id": user, "test_account": user == TEST_USER}


@app.post("/api/auth/test-login")
def test_login(response: Response):
    with db.connect() as conn:
        db.ensure_user(conn, TEST_USER)
    _set_cookie(response, TEST_USER)
    return {"user_id": TEST_USER, "test_account": True}


@app.get("/api/conversations")
def list_conversations(user: str = Depends(current_user)):
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT c.id, c.title, c.created_at,
                      (SELECT count(*) FROM messages m WHERE m.conversation_id = c.id) AS message_count
               FROM conversations c WHERE c.user_id = %s
               ORDER BY c.created_at DESC LIMIT 50""",
            (user,),
        ).fetchall()
    return {"conversations": orchestrator._clean_rows(rows)}


@app.post("/api/conversations")
def create_conversation(user: str = Depends(current_user)):
    cid = orchestrator._new_id()
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO conversations (id, user_id, title) VALUES (%s, %s, 'New chat')", (cid, user)
        )
    return {"id": cid, "title": "New chat"}


def _own_conversation(conn, user: str, cid: str) -> None:
    row = conn.execute(
        "SELECT id FROM conversations WHERE id = %s AND user_id = %s", (cid, user)
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Conversation not found")


@app.get("/api/conversations/{cid}/messages")
def list_messages(cid: str, user: str = Depends(current_user)):
    with db.connect() as conn:
        _own_conversation(conn, user, cid)
        rows = conn.execute(
            """SELECT m.id, m.role, m.content, m.intent, m.topic, m.difficulty, m.trace_json, m.created_at,
                      f.rating AS feedback
               FROM messages m
               LEFT JOIN feedback f ON f.message_id = m.id
               WHERE m.conversation_id = %s AND (m.role = 'user' OR m.content <> '')
               ORDER BY m.created_at ASC""",
            (cid,),
        ).fetchall()
    return {"messages": orchestrator._clean_rows(rows)}


@app.post("/api/conversations/{cid}/messages")
def post_message(cid: str, body: MessageIn, user: str = Depends(current_user)):
    try:
        return orchestrator.process_text(user, cid, body.text)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/api/conversations/{cid}/upload")
async def upload_resume(cid: str, file: UploadFile = File(...), user: str = Depends(current_user)):
    data = await file.read()
    conv_id = None if cid == "new" else cid
    if conv_id:
        with db.connect() as conn:
            _own_conversation(conn, user, conv_id)
    return orchestrator.handle_resume_upload(user, conv_id, file.filename or "resume", data)


@app.post("/api/messages/{mid}/feedback")
def post_feedback(mid: str, body: FeedbackIn, user: str = Depends(current_user)):
    if body.rating not in ("happy", "neutral", "not_happy"):
        raise HTTPException(status_code=400, detail="rating must be happy, neutral or not_happy")
    with db.connect() as conn:
        row = conn.execute(
            """SELECT m.id FROM messages m JOIN conversations c ON c.id = m.conversation_id
               WHERE m.id = %s AND c.user_id = %s""",
            (mid, user),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Message not found")
        conn.execute(
            """INSERT INTO feedback (message_id, rating, source) VALUES (%s, %s, 'human')
               ON CONFLICT (message_id) DO UPDATE SET rating = EXCLUDED.rating, created_at = now()""",
            (mid, body.rating),
        )
    return {"ok": True, "message_id": mid, "rating": body.rating, "source": "human"}


@app.get("/api/dashboard", dependencies=[Depends(require_admin)])
def get_dashboard():
    return dashboard.summary()


def run():
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=int(os.getenv("PORT", "8000")), reload=False)


if __name__ == "__main__":
    run()
