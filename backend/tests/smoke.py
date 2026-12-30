"""Manual smoke test. Runs a fixed list of KB questions and one made-up resume against a running API.

Run (backend venv):
  python tests/smoke.py              # uses http://127.0.0.1:8000
  python tests/smoke.py https://your-api-url
"""

import os
import sys
import time

import httpx

BASE = (sys.argv[1] if len(sys.argv) > 1 else os.getenv("API_URL", "http://127.0.0.1:8000")).rstrip("/")
DATA = os.path.join(os.path.dirname(__file__), "..", "data", "test_resumes")

KB_QUESTIONS = [
    ("What are the fees for the AI FDE Accelerator?", "Rs 20,060 Standard and Rs 25,000 with Placement Support"),
    ("When does the AI FDE Accelerator cohort start?", "18 Jan to 26 Feb 2027, 6 weeks"),
    ("Who founded Alumnx AI Labs?", "Vijender Pochampally"),
    ("Compare the Standard plan and the Placement Support plan.", "both plans, differences"),
    ("Who is the Personalised AI Mentorship for?", "senior professionals (CXOs, VPs, heads, senior managers)"),
    ("Do you offer EMI or instalment payments for the course fee?", "NOT in KB + knowledge gap logged"),
]


def show(msg: dict) -> None:
    tr = msg.get("trace_json") or {}
    tok = tr.get("tokens") or {}
    print(f"  intent={msg.get('intent')} topic={msg.get('topic')} difficulty={msg.get('difficulty')}")
    print("  answer:", (msg.get("content") or "")[:500].replace("\n", "\n          "))
    for s in tr.get("steps", []):
        print(f"    - {s.get('step')} [{s.get('model', '')}] {str(s.get('detail', ''))[:110]}")
    print(f"  tokens in/out = {tok.get('input')}/{tok.get('output')}  cost = ${tok.get('cost_usd')} (Rs {tok.get('cost_inr')})")


def main() -> int:
    s = httpx.Client(base_url=BASE, timeout=180.0)
    print("health:", s.get("/api/health").json())
    s.get("/api/session")
    print("\n=== KB questions ===")
    cid = None
    for q, expected in KB_QUESTIONS:
        if not cid:
            cid = s.post("/api/conversations").json()["id"]
        print(f"\nQ: {q}\n  expected: {expected}")
        r = s.post(f"/api/conversations/{cid}/messages", json={"text": q})
        r.raise_for_status()
        show(r.json()["message"])
    if cid:
        mid = r.json()["message"]["id"]
        fb = s.post(f"/api/messages/{mid}/feedback", json={"rating": "happy"})
        print("\nfeedback:", fb.status_code, fb.json())

    print("\n=== Resume upload (made-up DOCX) ===")
    with open(os.path.join(DATA, "test_resume.docx"), "rb") as f:
        r = s.post(f"/api/conversations/{cid}/upload", files={"file": ("test_resume.docx", f.read())})
    r.raise_for_status()
    show(r.json()["message"])
    jobs = (r.json()["message"].get("trace_json") or {}).get("jobs") or []
    for j in jobs[:5]:
        print(f"    job: {j['title']} @ {j['company']} score={j['score']} missing={j['missing_skills']}")

    print("\n=== Resume upload (scanned-looking PDF, no text) ===")
    with open(os.path.join(DATA, "scanned_no_text.pdf"), "rb") as f:
        r = s.post(f"/api/conversations/{cid}/upload", files={"file": ("scanned.pdf", f.read())})
    r.raise_for_status()
    show(r.json()["message"])

    print("\n=== Keep-alive small talk ===")
    r = s.post(f"/api/conversations/{cid}/messages", json={"text": "Thanks!"})
    r.raise_for_status()
    show(r.json()["message"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
