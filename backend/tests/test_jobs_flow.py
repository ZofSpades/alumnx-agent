"""Job flow test against running API: keyword search with no resume, then resume upload."""

import os
import sys

import httpx

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
DATA = os.path.join(os.path.dirname(__file__), "..", "data", "test_resumes")


def show(label, msg):
    tr = msg.get("trace_json") or {}
    tok = tr.get("tokens") or {}
    print(f"\n=== {label} | intent={msg.get('intent')} ===")
    print((msg.get("content") or "")[:900])
    for s in tr.get("steps", []):
        print(f"  - {s.get('step')} [{s.get('model', '')}] {str(s.get('detail', ''))[:130]}")
    print(f"  tokens in/out={tok.get('input')}/{tok.get('output')} cost=${tok.get('cost_usd')} (Rs {tok.get('cost_inr')})")
    for j in (tr.get("jobs") or [])[:10]:
        print(f"  JOB score={j['score']} | {j['title']} @ {j['company'] or '-'} | {j['location']} | match={j['matched_skills']} | miss={j['missing_skills']} | {j['reason']} | {j['link']}")


def main():
    s = httpx.Client(base_url=BASE, timeout=240)
    s.get("/api/session")
    cid = s.post("/api/conversations").json()["id"]
    r = s.post(f"/api/conversations/{cid}/messages", json={"text": "Find AI engineer jobs in India"})
    r.raise_for_status()
    show("keyword job search", r.json()["message"])
    with open(os.path.join(DATA, "test_resume.docx"), "rb") as f:
        r = s.post(f"/api/conversations/{cid}/upload", files={"file": ("test_resume.docx", f.read())})
    r.raise_for_status()
    show("resume upload", r.json()["message"])


if __name__ == "__main__":
    sys.exit(main())
