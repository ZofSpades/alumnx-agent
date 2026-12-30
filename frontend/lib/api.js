"use client";

// Empty = same origin. next.config.mjs rewrites /api/* to the backend.
export const API = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/$/, "");

export async function api(path, options = {}) {
  const res = await fetch(API + path, {
    credentials: "include",
    ...options,
    headers: {
      ...(options.body && !(options.body instanceof FormData)
        ? { "Content-Type": "application/json" }
        : {}),
      ...(options.headers || {}),
    },
  });
  let data = null;
  try {
    data = await res.json();
  } catch (e) {
    data = null;
  }
  if (!res.ok) {
    const msg = (data && (data.detail || data.message)) || `Request failed (${res.status})`;
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return data;
}

export function inr(usd, rate = 90) {
  const v = (usd || 0) * rate;
  return "Rs " + (v < 1 ? v.toFixed(2) : v.toFixed(1));
}

export function fmtUsd(usd) {
  const v = usd || 0;
  if (v === 0) return "$0";
  return "$" + (v < 0.01 ? v.toFixed(5) : v.toFixed(4));
}

export function fmtTime(iso) {
  try {
    return new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  } catch (e) {
    return "";
  }
}

export function fmtDate(iso) {
  try {
    return new Date(iso).toLocaleDateString([], { day: "2-digit", month: "short" });
  } catch (e) {
    return "";
  }
}
