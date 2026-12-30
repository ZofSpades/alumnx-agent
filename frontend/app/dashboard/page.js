"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api, fmtDate, fmtUsd, inr } from "@/lib/api";

const LABELS = { happy: "Happy", neutral: "Neutral", not_happy: "Not happy" };

function Bars({ counts, tone }) {
  const total = Object.values(counts || {}).reduce((a, b) => a + b, 0);
  return (
    <div>
      {["happy", "neutral", "not_happy"].map((k) => {
        const v = counts?.[k] || 0;
        const pct = total ? Math.round((v / total) * 100) : 0;
        return (
          <div className="bar-row" key={k}>
            <span>{LABELS[k]}</span>
            <div className={"bar " + (tone || "") + (k === "not_happy" ? " bad" : "")}>
              <i style={{ width: pct + "%" }} />
            </div>
            <span>
              {v} ({pct}%)
            </span>
          </div>
        );
      })}
    </div>
  );
}

function HBar({ rows, labelKey, valueKey, tone }) {
  const max = Math.max(1, ...rows.map((r) => Number(r[valueKey] || 0)));
  return (
    <div>
      {rows.length === 0 && <div className="muted">No data yet.</div>}
      {rows.map((r, i) => (
        <div className="bar-row" key={i}>
          <span title={String(r[labelKey])}>{String(r[labelKey])}</span>
          <div className={"bar " + (tone || "")}>
            <i style={{ width: Math.round((Number(r[valueKey] || 0) / max) * 100) + "%" }} />
          </div>
          <span>{String(r[valueKey])}</span>
        </div>
      ))}
    </div>
  );
}

function Pill({ value, source }) {
  if (!value) return <span className="muted">—</span>;
  return (
    <span className={"pill " + value}>
      {LABELS[value] || value}
      {source ? ` · ${source}` : ""}
    </span>
  );
}

export default function DashboardPage() {
  const [token, setToken] = useState("");
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const saved = window.localStorage.getItem("alumnx_admin") || "";
    setToken(saved);
    if (saved) load(saved);
  }, []);

  async function load(t) {
    setErr("");
    setLoading(true);
    try {
      const d = await api("/api/dashboard", { headers: { "X-Admin-Token": t } });
      setData(d);
      window.localStorage.setItem("alumnx_admin", t);
    } catch (e) {
      setErr(e.message);
      setData(null);
    }
    setLoading(false);
  }

  const t = data?.totals;

  return (
    <div className="page">
      <div className="dash">
        <div className="dash-head">
          <h1>Analytics dashboard</h1>
          <Link href="/" className="btn" style={{ textDecoration: "none" }}>
            ← Back to chat
          </Link>
        </div>

        <div className="card" style={{ maxWidth: "none", marginBottom: 12 }}>
          <div className="row-gap" style={{ marginTop: 0 }}>
            <input
              className="input"
              type="password"
              placeholder="Admin token"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && load(token)}
            />
            <button className="btn btn-primary" onClick={() => load(token)} disabled={loading}>
              {loading ? "Loading…" : "Open dashboard"}
            </button>
            <span className="muted">
              Token is set in the backend env as ADMIN_TOKEN. It is not stored in the repo.
            </span>
          </div>
          {err && <div className="error-bar" style={{ marginTop: 10, borderRadius: 6 }}>{err}</div>}
        </div>

        {data && (
          <>
            {t && (
              <div className="stats">
                <div className="stat">
                  <span>Conversations</span>
                  <b>{t.conversations}</b>
                </div>
                <div className="stat">
                  <span>Agent answers</span>
                  <b>{t.answers}</b>
                </div>
                <div className="stat">
                  <span>Est. cost (list price)</span>
                  <b>{fmtUsd(t.cost_usd)}</b>
                  <span>{inr(t.cost_inr)}</span>
                </div>
                <div className="stat">
                  <span>Tokens (in / out)</span>
                  <b>
                    {(t.input_tokens / 1000).toFixed(1)}k / {(t.output_tokens / 1000).toFixed(1)}k
                  </b>
                </div>
                <div className="stat">
                  <span>Knowledge gaps logged</span>
                  <b>{t.knowledge_gaps}</b>
                </div>
                <div className="stat">
                  <span>KB chunks (pgvector)</span>
                  <b>{t.kb_chunks}</b>
                </div>
              </div>
            )}
            <p className="muted" style={{ marginTop: 8 }}>
              {t?.pricing_note}
            </p>

            <div className="grid2">
              <div className="panel">
                <h3>Question topics</h3>
                <div className="src">From the intent router label on knowledge questions.</div>
                <HBar rows={data.topics || []} labelKey="topic" valueKey="count" />
              </div>
              <div className="panel">
                <h3>Intents</h3>
                <div className="src">All agent replies, by router intent.</div>
                <HBar rows={data.intents || []} labelKey="intent" valueKey="count" tone="ai" />
              </div>

              <div className="panel">
                <h3>Satisfaction — Human provided</h3>
                <div className="src">
                  Source: human · level: per message · Happy / Neutral / Not happy buttons ({data.satisfaction_human.total} ratings)
                </div>
                <Bars counts={data.satisfaction_human.counts} tone="human" />
              </div>

              <div className="panel">
                <h3>Conversation sentiment — AI evaluated</h3>
                <div className="src">
                  Source: AI evaluated · per conversation · runs after every 3rd user message ({data.sentiment_ai.total} conversations scored)
                </div>
                <Bars counts={data.sentiment_ai.counts} tone="ai" />
              </div>

              <div className="panel">
                <h3>Conversation sentiment — Human provided</h3>
                <div className="src">
                  Source: human · latest feedback per conversation ({data.sentiment_human.total} conversations with human feedback). Kept separate from AI values.
                </div>
                <Bars counts={data.sentiment_human.counts} tone="human" />
              </div>

              <div className="panel">
                <h3>Cost by stage (list price)</h3>
                <div className="src">{t?.pricing_note}</div>
                <div className="scroll-x">
                  <table className="data">
                    <thead>
                      <tr>
                        <th>Stage</th>
                        <th>Calls</th>
                        <th>In tokens</th>
                        <th>Out tokens</th>
                        <th>Est. USD</th>
                        <th>Est. INR</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(data.cost_by_stage || []).map((r, i) => (
                        <tr key={i}>
                          <td>{r.stage}</td>
                          <td>{r.calls}</td>
                          <td>{r.input_tokens}</td>
                          <td>{r.output_tokens}</td>
                          <td>{fmtUsd(r.cost_usd)}</td>
                          <td>{inr(r.cost_usd)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="panel">
                <h3>Cost by day (list price)</h3>
                <div className="src">All LLM and embedding calls go through one logging wrapper.</div>
                {(data.cost_by_day || []).length === 0 && <div className="muted">No data yet.</div>}
                {(data.cost_by_day || []).map((r, i) => (
                  <div className="bar-row" key={i} style={{ gridTemplateColumns: "100px 1fr 110px" }}>
                    <span>{r.day}</span>
                    <div className="bar">
                      <i
                        style={{
                          width:
                            Math.round(
                              (r.cost_usd / Math.max(0.000001, ...data.cost_by_day.map((x) => x.cost_usd))) * 100
                            ) + "%",
                        }}
                      />
                    </div>
                    <span>
                      {fmtUsd(r.cost_usd)} · {r.calls} calls
                    </span>
                  </div>
                ))}
              </div>

              <div className="panel">
                <h3>Knowledge gaps</h3>
                <div className="src">
                  Questions the Knowledge Base could not answer (below T_none gate). Grouped by topic; newest first.
                </div>
                {(data.gaps || []).length === 0 && <div className="muted">No gaps logged yet.</div>}
                {(data.gaps || []).length > 0 && (
                  <div className="scroll-x">
                    <table className="data">
                      <thead>
                        <tr>
                          <th>Topic</th>
                          <th>Question</th>
                          <th>When</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.gaps.map((g) => (
                          <tr key={g.id}>
                            <td>
                              <span className="pill neutral">{g.topic || "other"}</span>
                            </td>
                            <td>{g.question}</td>
                            <td>{fmtDate(g.created_at)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>

            <div className="panel" style={{ marginTop: 12 }}>
              <h3>Conversations</h3>
              <div className="src">
                Human feedback and AI evaluated sentiment are shown in separate columns and never merged.
              </div>
              <div className="scroll-x">
                <table className="data">
                  <thead>
                    <tr>
                      <th>Chat</th>
                      <th>Started</th>
                      <th>User msgs</th>
                      <th>Tokens</th>
                      <th>Est. cost</th>
                      <th>Human feedback (last)</th>
                      <th>AI sentiment (last, with reason)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(data.conversations || []).map((c) => (
                      <tr key={c.id}>
                        <td>{c.title}</td>
                        <td>{fmtDate(c.created_at)}</td>
                        <td>{c.user_messages}</td>
                        <td>{c.tokens}</td>
                        <td>
                          {fmtUsd(c.cost_usd)} ({inr(c.cost_usd)})
                        </td>
                        <td>
                          <Pill value={c.human_feedback_last} source="human" />
                        </td>
                        <td>
                          <Pill value={c.ai_sentiment_last} source="AI" />
                          {c.ai_sentiment_reason ? (
                            <div className="muted" style={{ marginTop: 2 }}>
                              {c.ai_sentiment_reason}
                            </div>
                          ) : null}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div style={{ height: 30 }} />
            <p className="muted">
              Reminder: “Human provided” values come from user feedback buttons. “AI evaluated” values
              come from the sentiment model. They answer different questions and are never added together.
            </p>
          </>
        )}
      </div>
    </div>
  );
}
