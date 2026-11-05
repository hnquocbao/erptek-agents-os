// Tiny Paperclip API client for the deterministic fake agents (EAO-2 spike).
// Auth comes from env injected by the process adapter: PAPERCLIP_API_URL,
// PAPERCLIP_API_KEY (short-lived run JWT), PAPERCLIP_RUN_ID, PAPERCLIP_AGENT_ID ...
export const env = process.env;
const base = (env.PAPERCLIP_API_URL || "http://127.0.0.1:3100").replace(/\/$/, "");

export async function api(method, path, body, extraHeaders = {}) {
  const res = await fetch(`${base}/api${path}`, {
    method,
    headers: {
      "content-type": "application/json",
      authorization: `Bearer ${env.PAPERCLIP_API_KEY}`,
      "x-paperclip-run-id": env.PAPERCLIP_RUN_ID,
      ...extraHeaders,
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await res.text();
  let json;
  try { json = text ? JSON.parse(text) : null; } catch { json = { raw: text }; }
  return { status: res.status, body: json };
}

export const log = (...a) => console.log(`[${env.FAKE_NAME || "agent"}]`, ...a);
