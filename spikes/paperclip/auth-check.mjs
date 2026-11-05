#!/usr/bin/env node
// EAO-2 criterion 3: authenticated mode (private exposure) -- a non-member cannot read a company.
// Targets a SEPARATE server on :3101 (PAPERCLIP_AUTH_URL) started by ./run.sh auth (own DB paperclip_auth).
// First run consumes the one-time bootstrap invite (via `paperclipai auth bootstrap-ceo`); later runs sign in.
import { execFileSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { mkdirSync, writeFileSync } from "node:fs";

const here = dirname(fileURLToPath(import.meta.url));
const BASE = (process.env.PAPERCLIP_AUTH_URL || "http://127.0.0.1:3101").replace(/\/$/, "");
const PASS = "Spike-pass-123456";
const results = []; const evidence = { base: BASE, checks: [] };
const check = (name, ok, detail = "") => { results.push(ok); evidence.checks.push({ name, ok, detail }); console.log(`  ${ok ? "PASS" : "FAIL"}  ${name}${detail ? "  -- " + detail : ""}`); };

class Session {
  constructor(label) { this.label = label; this.cookie = ""; }
  async req(method, path, body) {
    const res = await fetch(`${BASE}${path}`, { method, redirect: "manual",
      headers: { "content-type": "application/json", origin: BASE, ...(this.cookie ? { cookie: this.cookie } : {}) },
      body: body === undefined ? undefined : JSON.stringify(body) });
    const sc = res.headers.getSetCookie?.() || [];
    if (sc.length) this.cookie = sc.map((c) => c.split(";")[0]).join("; ");
    const text = await res.text(); let json; try { json = JSON.parse(text); } catch { json = text.slice(0, 200); }
    return { status: res.status, body: json };
  }
  async signIn(email, name) {
    let r = await this.req("POST", "/api/auth/sign-up/email", { email, password: PASS, name });
    if (r.status >= 300) r = await this.req("POST", "/api/auth/sign-in/email", { email, password: PASS });
    if (r.status >= 300) throw new Error(`auth failed for ${email}: ${r.status} ${JSON.stringify(r.body)}`);
  }
}

const health = await (await fetch(`${BASE}/api/health`)).json();
console.log(`auth server: mode=${health.deploymentMode}/${health.deploymentExposure} bootstrap=${health.bootstrapStatus}`);
check("server runs in authenticated/private mode", health.deploymentMode === "authenticated" && health.deploymentExposure === "private");

const admin = new Session("admin"), outsider = new Session("outsider"), anon = new Session("anon");
await admin.signIn("admin@erptek.test", "Spike Admin");
if (health.bootstrapStatus === "bootstrap_pending") {
  const out = execFileSync(join(here, "node_modules/.bin/paperclipai"), ["auth", "bootstrap-ceo", "-d", join(here, "data-auth"), "--base-url", BASE],
    { env: { ...process.env, PAPERCLIP_HOME: join(here, "data-auth"), PATH: `${join(here, "node_modules/.bin")}:${process.env.PATH}`,
      DATABASE_URL: process.env.AUTH_DATABASE_URL || "postgres://postgres:postgres@localhost:5432/paperclip_auth" }, encoding: "utf8" });
  const token = out.match(/\/invite\/(pcp_bootstrap_[0-9a-f]+)/)?.[1];
  const acc = await admin.req("POST", `/api/invites/${token}/accept`, { requestType: "human" });
  check("bootstrap invite accepted by first admin", acc.status < 300, `HTTP ${acc.status}`);
}
const ses = await admin.req("GET", "/api/auth/get-session");
check("admin has a session", !!ses.body?.user?.email, ses.body?.user?.email);

let companies = (await admin.req("GET", "/api/companies")).body;
let co = Array.isArray(companies) && companies.find((c) => c.name === "ERPTEK Delivery (auth test)");
if (!co) { const r = await admin.req("POST", "/api/companies", { name: "ERPTEK Delivery (auth test)", description: "authenticated-mode check" }); co = r.body; }
check("admin (member) can create/read the company", !!co?.id, `id=${co?.id}`);
const mine = await admin.req("GET", `/api/companies/${co.id}`);
check("member reads company -> 200", mine.status === 200, `HTTP ${mine.status}`);

await outsider.signIn("outsider@erptek.test", "Outsider");
const probes = [["company", `/api/companies/${co.id}`], ["agents", `/api/companies/${co.id}/agents`],
  ["issues", `/api/companies/${co.id}/issues`], ["activity", `/api/companies/${co.id}/activity`], ["costs", `/api/companies/${co.id}/costs/summary`]];
for (const [label, path] of probes) {
  const r = await outsider.req("GET", path);
  check(`non-member GET ${label} -> 403`, r.status === 403, `HTTP ${r.status} ${JSON.stringify(r.body).slice(0, 90)}`);
}
const outList = await outsider.req("GET", "/api/companies?scope=accessible");
check("non-member's company list is empty", Array.isArray(outList.body) && outList.body.length === 0, JSON.stringify(outList.body).slice(0, 80));
const write = await outsider.req("POST", `/api/companies/${co.id}/issues`, { title: "intruder" });
check("non-member cannot create issues (403)", write.status === 403, `HTTP ${write.status}`);
const un = await anon.req("GET", `/api/companies/${co.id}`);
check("unauthenticated request -> 401", un.status === 401, `HTTP ${un.status}`);

mkdirSync(join(here, "evidence"), { recursive: true });
writeFileSync(join(here, "evidence", "auth-check.json"), JSON.stringify(evidence, null, 2));
console.log(`\nSUMMARY: ${results.filter(Boolean).length}/${results.length} checks passed`);
process.exit(results.every(Boolean) ? 0 : 1);
