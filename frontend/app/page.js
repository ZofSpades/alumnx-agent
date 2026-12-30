"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { api, fmtDate, fmtTime, fmtUsd, inr } from "@/lib/api";

const SUGGESTIONS = [
  "What are the fees for the AI FDE Accelerator?",
  "When does the next cohort start?",
  "Compare the Standard plan and the Placement Support plan.",
  "Find Python backend jobs in Hyderabad",
];

function JobCards({ jobs, withResume }) {
  if (!jobs || jobs.length === 0) return null;
  return (
    <div className="jobs">
      {jobs.map((j) => (
        <div className="job-card" key={j.job_id + j.title}>
          <div>
            {j.score !== null && j.score !== undefined && <span className="job-score">Fit {j.score}/100</span>}
            <div className="jt">{j.title}</div>
            <div className="jc">
              {j.company || "Company not listed"}
              {j.location ? " · " + j.location : ""}
            </div>
          </div>
          {withResume && (j.matched_skills?.length > 0 || j.missing_skills?.length > 0) && (
            <div className="job-tags">
              {(j.matched_skills || []).map((s, i) => (
                <span className="tag" key={"m" + i}>
                  ✓ {s}
                </span>
              ))}
              {(j.missing_skills || []).map((s, i) => (
                <span className="tag missing" key={"x" + i}>
                  missing: {s}
                </span>
              ))}
            </div>
          )}
          {j.reason && <div className="job-reason">{j.reason}</div>}
          {withResume && j.learn_next && (
            <div className="job-reason">
              <b>Learn next (AI suggestion):</b> {j.learn_next}
            </div>
          )}
          {j.link && (
            <div style={{ marginTop: 5 }}>
              <a href={j.link} target="_blank" rel="noreferrer">
                Open job on Alumnx Jobs →
              </a>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

function Trace({ trace }) {
  if (!trace) return null;
  const steps = trace.steps || [];
  const tok = trace.tokens || {};
  const byStage = tok.by_stage || [];
  return (
    <details className="trace">
      <summary>Agent trace ({steps.length} steps)</summary>
      <ol>
        {steps.map((s, i) => (
          <li key={i}>
            <b>{s.step}</b>
            {s.model ? <span className="model"> · {s.model}</span> : null}
            {s.input_tokens !== undefined && s.input_tokens !== null ? (
              <span className="model">
                {" "}
                · {s.input_tokens} in / {s.output_tokens} out · {fmtUsd(s.cost_usd)}
              </span>
            ) : null}
            <div>{s.detail}</div>
          </li>
        ))}
      </ol>
      {byStage.length > 0 && (
        <table className="trace-table">
          <thead>
            <tr>
              <th>Stage</th>
              <th>Model</th>
              <th>In</th>
              <th>Out</th>
              <th>Cost</th>
            </tr>
          </thead>
          <tbody>
            {byStage.map((r, i) => (
              <tr key={i}>
                <td>{r.stage}</td>
                <td>{r.model}</td>
                <td>{r.input_tokens}</td>
                <td>{r.output_tokens}</td>
                <td>{fmtUsd(r.cost_usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </details>
  );
}

// Small markdown render: bold, inline code and "* " bullets. Everything else stays plain text.
function md(text) {
  const esc = String(text || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
  return esc
    .replace(/\*\*(.+?)\*\*/g, "<b>$1</b>")
    .replace(/`([^`\n]+)`/g, "<code>$1</code>")
    .replace(/^\s*\*\s+/gm, "• ");
}

export default function ChatPage() {
  const [session, setSession] = useState(null);
  const [convs, setConvs] = useState([]);
  const [cid, setCid] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [traceOn, setTraceOn] = useState(true);
  const [err, setErr] = useState("");
  const fileRef = useRef(null);
  const endRef = useRef(null);

  useEffect(() => {
    init();
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  async function init() {
    try {
      const s = await api("/api/session");
      setSession(s);
      const d = await api("/api/conversations");
      setConvs(d.conversations || []);
    } catch (e) {
      setErr("Cannot reach the server. Check that the backend is running.");
    }
  }

  async function loadConvs() {
    try {
      const d = await api("/api/conversations");
      setConvs(d.conversations || []);
    } catch (e) {
      /* ignore list refresh errors */
    }
  }

  async function reload(id) {
    const d = await api(`/api/conversations/${id}/messages`);
    setMessages(d.messages || []);
  }

  async function openConv(id) {
    setErr("");
    setCid(id);
    try {
      await reload(id);
    } catch (e) {
      setErr(e.message);
    }
  }

  function newChat() {
    setCid(null);
    setMessages([]);
    setErr("");
  }

  async function ensureConv() {
    if (cid) return cid;
    const d = await api("/api/conversations", { method: "POST" });
    setCid(d.id);
    await loadConvs();
    return d.id;
  }

  async function send(text) {
    const t = (text ?? input).trim();
    if (!t || busy) return;
    setInput("");
    setErr("");
    setBusy(true);
    const optimistic = {
      id: "tmp-" + Date.now(),
      role: "user",
      content: t,
      created_at: new Date().toISOString(),
    };
    setMessages((m) => [...m, optimistic]);
    try {
      const id = await ensureConv();
      await api(`/api/conversations/${id}/messages`, {
        method: "POST",
        body: JSON.stringify({ text: t }),
      });
      await reload(id);
      await loadConvs();
    } catch (e) {
      setErr(e.message);
      setMessages((m) => m.filter((x) => x.id !== optimistic.id));
      setInput(t);
    }
    setBusy(false);
  }

  async function upload(file) {
    if (!file || busy) return;
    setErr("");
    setBusy(true);
    const optimistic = {
      id: "tmp-" + Date.now(),
      role: "user",
      content: `[Resume uploaded: ${file.name}]`,
      created_at: new Date().toISOString(),
    };
    setMessages((m) => [...m, optimistic]);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const target = cid || "new";
      const d = await api(`/api/conversations/${target}/upload`, { method: "POST", body: fd });
      setCid(d.conversation_id);
      await reload(d.conversation_id);
      await loadConvs();
    } catch (e) {
      setErr(e.message);
      setMessages((m) => m.filter((x) => x.id !== optimistic.id));
    }
    setBusy(false);
    if (fileRef.current) fileRef.current.value = "";
  }

  async function feedback(mid, rating) {
    try {
      await api(`/api/messages/${mid}/feedback`, {
        method: "POST",
        body: JSON.stringify({ rating }),
      });
      setMessages((m) => m.map((x) => (x.id === mid ? { ...x, feedback: rating } : x)));
    } catch (e) {
      setErr(e.message);
    }
  }

  const hasResume = messages.some(
    (m) => m.role === "user" && (m.content || "").startsWith("[Resume uploaded:")
  );

  return (
    <div className="wa-shell">
      <aside className="sidebar">
        <div className="side-head">
          <h1>Alumnx Assistant</h1>
          <p>Knowledge Base help + jobs board</p>
        </div>
        <div className="side-actions">
          <button className="btn btn-primary" onClick={newChat} style={{ flex: 1 }}>
            + New chat
          </button>
        </div>
        <div className="conv-list">
          {convs.length === 0 && (
            <div style={{ padding: "10px 16px" }} className="muted">
              No chats yet.
            </div>
          )}
          {convs.map((c) => (
            <button
              key={c.id}
              className={"conv-item" + (c.id === cid ? " active" : "")}
              onClick={() => openConv(c.id)}
            >
              <div className="conv-title">{c.title}</div>
              <div className="conv-sub">
                {fmtDate(c.created_at)} · {c.message_count} message(s)
              </div>
            </button>
          ))}
        </div>
        <div className="side-foot">
          {session ? (
            <>
              Signed in as <b>{session.test_account ? "Test account (reviewer)" : "Guest"}</b>
              <br />
              <Link href="/login">Switch account</Link> · <Link href="/dashboard">Dashboard</Link>
            </>
          ) : (
            "Loading…"
          )}
        </div>
      </aside>

      <main className="chat">
        <div className="chat-head">
          <div className="who">
            <b>Alumnx Assistant</b>
            <span>
              AI help agent · answers from the Alumnx Knowledge Base{" "}
              {session?.test_account ? <span className="badge">Test account</span> : null}
            </span>
          </div>
          <label className="toggle">
            <input
              type="checkbox"
              checked={traceOn}
              onChange={(e) => setTraceOn(e.target.checked)}
            />
            Agent trace
          </label>
          <Link href="/login" className="btn" style={{ textDecoration: "none" }}>
            Test account
          </Link>
          <Link href="/dashboard" className="btn" style={{ textDecoration: "none" }}>
            Dashboard
          </Link>
        </div>

        {err && <div className="error-bar">{err}</div>}

        <div className="messages">
          <div className="messages-inner">
            {messages.length === 0 && (
              <div className="empty">
                <h2>Hi! How can I help?</h2>
                <p>
                  Ask about Alumnx AI Labs courses, fees, cohort dates, founders or placement. Or
                  attach a resume (PDF / DOCX) to get job matches from the Alumnx Jobs board.
                </p>
                <div className="suggest">
                  {SUGGESTIONS.map((s) => (
                    <button key={s} onClick={() => send(s)}>
                      {s}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((m) => {
              const isUser = m.role === "user";
              const tr = m.trace_json || null;
              const tok = tr?.tokens || {};
              const jobs = tr?.jobs || [];
              const isResumeAnswer =
                m.intent === "resume_upload" ||
                (m.intent === "error" && m.content && m.content.includes("services"));
              return (
                <div className={"row " + (isUser ? "user" : "assistant")} key={m.id}>
                  <div className="bubble">
                    <span dangerouslySetInnerHTML={{ __html: md(m.content) }} />
                    {!isUser && jobs.length > 0 && <JobCards jobs={jobs} withResume={hasResume || m.intent === "resume_upload"} />}
                    {!isUser && m.id && (
                      <div className="meta">
                        {fmtTime(m.created_at)}
                        {tok.cost_usd !== undefined && (
                          <>
                            {" "}
                            · est. {fmtUsd(tok.cost_usd)} ({inr(tok.cost_inr)})
                          </>
                        )}
                        {tok.input !== undefined && (
                          <>
                            {" "}
                            · {tok.input + tok.output} tokens
                          </>
                        )}
                      </div>
                    )}
                    {isUser && <div className="meta">{fmtTime(m.created_at)}</div>}
                    {!isUser && m.id && (
                      <div className="fb">
                        <span>Was this helpful?</span>
                        {[
                          ["happy", "🙂 Happy"],
                          ["neutral", "😐 Neutral"],
                          ["not_happy", "🙁 Not happy"],
                        ].map(([value, label]) => (
                          <button
                            key={value}
                            className={m.feedback === value ? "on" : ""}
                            onClick={() => feedback(m.id, value)}
                          >
                            {label}
                          </button>
                        ))}
                        {m.feedback && <span className="muted">saved (human feedback)</span>}
                      </div>
                    )}
                    {!isUser && traceOn && tr && <Trace trace={tr} />}
                  </div>
                </div>
              );
            })}

            {busy && (
              <div className="row assistant">
                <div className="bubble">
                  <span className="typing">
                    <i></i>
                    <i></i>
                    <i></i>
                  </span>{" "}
                  <span className="muted">thinking…</span>
                </div>
              </div>
            )}
            <div ref={endRef} />
          </div>
        </div>

        <div className="composer">
          <div className="composer-inner">
            <input
              ref={fileRef}
              type="file"
              accept=".pdf,.docx"
              style={{ display: "none" }}
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) upload(f);
              }}
            />
            <button
              className="icon-btn"
              title="Attach resume (PDF or DOCX)"
              onClick={() => fileRef.current?.click()}
              disabled={busy}
            >
              📎
            </button>
            <input
              type="text"
              placeholder="Type a message…"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  send();
                }
              }}
              disabled={busy}
            />
            <button className="send-btn" onClick={() => send()} disabled={busy || !input.trim()} title="Send">
              ➤
            </button>
          </div>
          <div className="hint">
            Costs are estimates at list price (USD 1 = Rs 90), not a bill. Use only your own resume
            or a made-up one. Do not share personal data.
          </div>
        </div>
      </main>
    </div>
  );
}
