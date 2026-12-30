"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";

export default function LoginPage() {
  const [session, setSession] = useState(null);
  const [err, setErr] = useState("");
  const router = useRouter();

  useEffect(() => {
    api("/api/session")
      .then(setSession)
      .catch(() => setErr("Cannot reach the server. Check that the backend is running."));
  }, []);

  async function openTestAccount() {
    setErr("");
    try {
      await api("/api/auth/test-login", { method: "POST" });
      router.push("/");
    } catch (e) {
      setErr(e.message);
    }
  }

  return (
    <div className="page">
      <div className="card">
        <h1>Alumnx Assistant</h1>
        <p className="muted">
          WhatsApp-style help agent for Alumnx AI Labs. No sign-up is needed: your browser gets a
          guest ID cookie, and your chats are saved under it.
        </p>
        {err && <div className="error-bar">{err}</div>}
        <div className="row-gap">
          <button className="btn btn-primary" onClick={openTestAccount}>
            Open test account (reviewer, one click)
          </button>
          <Link href="/" className="btn" style={{ textDecoration: "none" }}>
            Continue as guest
          </Link>
        </div>
        <p className="muted" style={{ marginTop: 14 }}>
          {session
            ? session.test_account
              ? "You are on the test account."
              : "You are a guest user. The test account opens with its own saved chats."
            : "Checking session…"}
        </p>
        <h2>What is inside</h2>
        <ul className="muted">
          <li>Knowledge Base chat with section citations, token counts and cost under each answer.</li>
          <li>Resume upload (PDF or DOCX) and job matches from the Alumnx Jobs board.</li>
          <li>Happy / Neutral / Not happy feedback, AI sentiment checks and an Analytics dashboard.</li>
        </ul>
        <p className="muted">
          <Link href="/dashboard">Open the Analytics dashboard</Link> (asks for the admin token).
        </p>
      </div>
    </div>
  );
}
