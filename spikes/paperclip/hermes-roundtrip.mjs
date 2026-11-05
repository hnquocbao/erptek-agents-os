#!/usr/bin/env node
// EAO-2 follow-up: Paperclip <-> Hermes round trip (ADR-0003 exit criterion, dev-box version).
// Needs: Paperclip on :3100 (local_trusted), Hermes API server on :8642 (profile erptek-staff-brain),
// stub model on :8700, and the Hermes CLI. The Hermes API key is read from the profile .env and is
// never printed or written to evidence (everything is passed through redact()).
import { mkdirSync, readFileSync, writeFileSync, chmodSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const BASE = (process.env.PAPERCLIP_URL || "http://127.0.0.1:3100").replace(/\/$/, "");
const HERMES_HOME = process.env.HERMES_HOME || "/home/user/src/hermes-home";
const HERMES_BIN = process.env.HERMES_BIN || "/home/user/src/hermes-venv/bin/hermes";
const GATEWAY = process.env.HERMES_GATEWAY_URL || "http://127.0.0.1:8642";
const PROFILE = process.env.HERMES_PROFILE || "erptek-staff-brain";
const CITATION = "LEG-02 · Hợp đồng đại lý v4 · §7.2";
const RUN = new Date().toISOString().replace(/[-:T]/g, "").slice(0, 14);

const envFile = readFileSync(join(HERMES_HOME, "profiles", PROFILE, ".env"), "utf8");
const HERMES_KEY = envFile.match(/^API_SERVER_KEY=(.+)$/m)?.[1]?.trim();
if (!HERMES_KEY) throw new Error("API_SERVER_KEY not found in profile .env");
const secrets = [HERMES_KEY];
const redact = (s) => secrets.reduce((t, k) => t.split(k).join("***REDACTED***"), typeof s === "string" ? s : JSON.stringify(s));

const cleanup = [];
const evidence = { run: RUN, steps: {} }; const results = [];
const say = (...a) => console.log(redact(a.join(" ")));
const check = (n, ok, d = "") => { results.push({ name: n, ok: !!ok, detail: redact(d) }); say(`  ${ok ? "PASS" : "FAIL"}  ${n}${d ? "  -- " + d : ""}`); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const list = (b) => (Array.isArray(b) ? b : b?.items || []);
async function api(method, path, body) {
  const res = await fetch(`${BASE}/api${path}`, { method, headers: { "content-type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
  const t = await res.text(); let j; try { j = t ? JSON.parse(t) : null; } catch { j = { raw: t }; }
  return { status: res.status, body: j };
}
const must = async (m, p, b) => { const r = await api(m, p, b); if (r.status >= 300) throw new Error(redact(`${m} ${p} -> ${r.status} ${JSON.stringify(r.body).slice(0, 400)}`)); return r.body; };
async function waitFor(fn, what, ms = 120000) { const t0 = Date.now(); for (;;) { const v = await fn(); if (v) return v; if (Date.now() - t0 > ms) throw new Error("timeout: " + what); await sleep(1000); } }
async function runLog(id) {
  const r = await api("GET", `/heartbeat-runs/${id}/log`);
  return redact((r.body?.content || "").split("\n").filter(Boolean).map((l) => { try { return JSON.parse(l).chunk; } catch { return l; } }).join(""));
}
const terminal = (r) => r && !["queued", "running", "scheduled_retry"].includes(r.status); // scheduled_retry = a continuation wake queued because the issue was left open
async function runsFor(cid, agentId) { return list((await api("GET", `/companies/${cid}/heartbeat-runs?agentId=${agentId}&limit=10`)).body); }
async function ensureAgent(cid, spec) {
  let a = list((await api("GET", `/companies/${cid}/agents`)).body).find((x) => x.name === spec.name && x.status !== "terminated");
  if (a && a.adapterType !== spec.adapterType) { await api("POST", `/agents/${a.id}/terminate`); a = null; }
  if (!a) a = await must("POST", `/companies/${cid}/agents`, spec);
  else a = await must("PATCH", `/agents/${a.id}`, { adapterConfig: spec.adapterConfig, reportsTo: spec.reportsTo ?? null });
  await waitFor(async () => { const c = await must("GET", `/agents/${a.id}`); return c.lifecycleState === "ready" && c.status !== "paused" ? c : null; }, `${spec.name} ready`, 30000)
    .catch(() => {});
  let cur = await must("GET", `/agents/${a.id}`);
  if (cur.lifecycleState === "verifying") { await api("POST", `/agents/${a.id}/lifecycle/retry`, {}); await sleep(6000); cur = await must("GET", `/agents/${a.id}`); }
  return cur;
}
// Cancel the agent's open issues (so Paperclip stops scheduling continuation/retry wakes) and wait for its runs to end.
async function settle(cid, agent) {
  for (const i of list((await api("GET", `/companies/${cid}/issues?assigneeAgentId=${agent.id}&status=todo,in_progress,in_review,blocked`)).body))
    await api("PATCH", `/issues/${i.id}`, { status: "cancelled", comment: "roundtrip settle" });
  await sleep(1000);
  await waitFor(async () => (await runsFor(cid, agent.id)).every(terminal), `${agent.name} idle`, 90000).catch(() => {});
}
async function issueAndWait(cid, agent, title, extra = {}) {
  const issue = await must("POST", `/companies/${cid}/issues`, { title, status: "todo", priority: "high", assigneeAgentId: agent.id, ...extra });
  const run = await waitFor(async () => { const r = (await runsFor(cid, agent.id)).filter((x) => (x.issueId === issue.id || x.contextSnapshot?.issueId === issue.id) && terminal(x)).pop(); return r || null; }, `run for ${issue.identifier}`).catch(async () => null);
  await sleep(3000);
  const full = (await api("GET", `/issues/${issue.id}`)).body;
  const comments = list((await api("GET", `/issues/${issue.id}/comments`)).body);
  return { issue: full, run, comments };
}

say(`Hermes round trip ${RUN}: Paperclip ${BASE}, gateway ${GATEWAY}, profile ${PROFILE}`);
const health = (await api("GET", "/health")).body;
check("Paperclip up (local_trusted)", health.deploymentMode === "local_trusted", health.version);
const gh = await fetch(`${GATEWAY}/health`).then((r) => r.status).catch(() => 0);
check("Hermes gateway reachable", gh === 200, `HTTP ${gh}`);

const company = list((await api("GET", "/companies")).body).find((c) => c.name === "ERPTEK Delivery" && c.status !== "archived")
  || await must("POST", "/companies", { name: "ERPTEK Delivery" });
const CID = company.id;
const controller = list((await api("GET", `/companies/${CID}/agents`)).body).find((a) => a.name === "Controller");

// ---- 1. hermes_gateway --------------------------------------------------------------------
say("\n[1] hermes_gateway: Staff brain");
const prior = list((await api("GET", `/companies/${CID}/agents`)).body).filter((a) => /^Staff brain/.test(a.name) && a.status !== "terminated");
for (const a of prior) await settle(CID, a);
const brain = await ensureAgent(CID, { name: "Staff brain", role: "researcher", title: "Staff brain (Hermes gateway)", reportsTo: controller?.id ?? null,
  capabilities: "Answers staff questions from the KB", adapterType: "hermes_gateway",
  adapterConfig: { apiBaseUrl: GATEWAY, apiKey: HERMES_KEY, paperclipApiUrl: BASE, timeoutSec: 120, sessionKeyStrategy: "issue" } });
const stored = JSON.stringify(brain.adapterConfig);
check("API key stored as secret_ref, not plaintext", stored.includes("secret_ref") && !stored.includes(HERMES_KEY));
// Hermes' own Paperclip key (what `join claim-key` yields); kept in a 0600 file, never in a prompt
const keyFile = join(here, "var", "staff-brain.paperclip.key"); mkdirSync(dirname(keyFile), { recursive: true });
const k = await must("POST", `/agents/${brain.id}/keys`, { name: `hermes-roundtrip-${RUN}` });
writeFileSync(keyFile, k.token, { mode: 0o600 }); chmodSync(keyFile, 0o600); secrets.push(k.token);

const q1 = await issueAndWait(CID, brain, `Answer: Can distributors return unopened stock? (${RUN})`);
evidence.steps.gateway_run = { status: q1.run?.status, error: q1.run?.error, errorCode: q1.run?.errorCode, issueStatus: q1.issue.status };
cleanup.push(q1.issue.id);
const log1 = q1.run ? await runLog(q1.run.id) : "";
say(`    run status=${q1.run?.status} error=${q1.run?.error ?? "-"}  issue=${q1.issue.identifier} status=${q1.issue.status} comments=${q1.comments.length}`);
say(log1.split("\n").filter(Boolean).map((l) => "    | " + l.slice(0, 220)).join("\n"));
evidence.steps.gateway_log = log1.split("\n").filter(Boolean).slice(0, 40);
check("Paperclip woke Staff brain on assignment and the run finished", q1.run?.status === "succeeded", `status=${q1.run?.status}`);
const answerSomewhere = log1.includes(CITATION) || q1.comments.some((c) => c.body?.includes(CITATION)) || JSON.stringify(q1.run?.resultJson ?? "").includes(CITATION);
check(`answer with citation "${CITATION}" returned to Paperclip (run output/result)`, answerSomewhere);
evidence.steps.gateway_comments = q1.comments.map((c) => ({ author: c.authorAgentId ? "agent" : "user", body: redact(c.body).slice(0, 300) }));

// callback: Hermes' terminal tool posts a comment with ITS OWN Paperclip key
const cbScript = join(here, "agents", "hermes_callback.sh");
const q2 = await must("POST", `/companies/${CID}/issues`, { title: `PROBE_CMD PAPERCLIP_URL=${BASE} PAPERCLIP_KEY_FILE=${keyFile} ${cbScript} __ID__ "return unopened goods" tag=${RUN}`, status: "backlog", priority: "high" });
await must("PATCH", `/issues/${q2.id}`, { title: q2.title.replace("__ID__", q2.id) });
await must("PATCH", `/issues/${q2.id}`, { assigneeAgentId: brain.id, status: "todo" });
cleanup.push(q2.id);
const run2 = await waitFor(async () => { const r = (await runsFor(CID, brain.id)).filter((x) => (x.issueId === q2.id || x.contextSnapshot?.issueId === q2.id) && terminal(x)).pop(); return r || null; }, "callback run");
const log2 = await runLog(run2.id); const comments2 = list((await api("GET", `/issues/${q2.id}/comments`)).body);
say(`    callback run status=${run2.status}; comments: ${comments2.map((c) => (c.authorAgentId === brain.id ? "[by Staff brain] " : "[other] ") + c.body.replace(/\n/g, " ").slice(0, 160)).join(" || ")}`);
evidence.steps.callback = { runStatus: run2.status, comments: comments2.map((c) => ({ byStaffBrain: c.authorAgentId === brain.id, body: redact(c.body).slice(0, 400) })) };
check("callback: Hermes posted the cited answer with its own Paperclip key (comment authored by Staff brain)",
  comments2.some((c) => c.authorAgentId === brain.id && c.body.includes(CITATION)), `${comments2.length} comments`);

await settle(CID, brain);
// activity log
const act = list((await api("GET", `/companies/${CID}/activity?agentId=${brain.id}&limit=300`)).body);
const counts = {}; for (const e of act) counts[e.action] = (counts[e.action] || 0) + 1;
evidence.steps.activity = counts; say("    activity for Staff brain: " + Object.entries(counts).map(([a, n]) => `${a}=${n}`).join(" "));
check("activity log shows the Hermes runs and its comment", (counts["issue.comment_added"] || 0) >= 1 && (counts["heartbeat.invoked"] || counts["cost.reported"] || counts["environment.lease_acquired"]));

// ---- 3. cost / budget ------------------------------------------------------------------------
say("\n[3] cost and budget for a gateway agent");
const costs = list((await api("GET", `/companies/${CID}/costs/by-agent`)).body).find((c) => c.agentId === brain.id);
evidence.steps.costs = costs ? { eventCount: costs.eventCount, costCents: costs.costCents, inputTokens: costs.inputTokens, outputTokens: costs.outputTokens } : null;
say("    cost row: " + JSON.stringify(evidence.steps.costs));
const run1Full = q1.run ? (await api("GET", `/heartbeat-runs/${q1.run.id}`)).body : {};
say(`    run usage: inputTokens=${run1Full.inputTokens} outputTokens=${run1Full.outputTokens} costUsd=${run1Full.costUsd} usageJson=${JSON.stringify(run1Full.usageJson ?? null).slice(0, 200)}`);
evidence.steps.run_usage = { inputTokens: run1Full.inputTokens, outputTokens: run1Full.outputTokens, costUsd: run1Full.costUsd, usageJson: run1Full.usageJson };
await must("POST", `/companies/${CID}/budgets/policies`, { scopeType: "agent", scopeId: brain.id, amount: 100, hardStopEnabled: true, unpricedUsagePolicy: "block" });
await settle(CID, brain);
const blocked = await api("POST", `/agents/${brain.id}/heartbeat/invoke`);
say(`    budget 100c with unpricedUsagePolicy=block -> invoke HTTP ${blocked.status} ${redact(blocked.body?.error ?? "")}`);
evidence.steps.budget_block = { http: blocked.status, error: blocked.body?.error };
const pol = await must("POST", `/companies/${CID}/budgets/policies`, { scopeType: "agent", scopeId: brain.id, amount: 100, hardStopEnabled: true, unpricedUsagePolicy: "allow" });
await sleep(500);
let allowed = await api("POST", `/agents/${brain.id}/heartbeat/invoke`);
for (let n = 0; n < 4 && allowed.status === 409; n++) { await sleep(3000); allowed = await api("POST", `/agents/${brain.id}/heartbeat/invoke`); } // policy change can take a moment to lift the block
say(`    same budget with unpricedUsagePolicy=allow -> invoke HTTP ${allowed.status} ${redact(allowed.body?.error ?? "")}`);
evidence.steps.budget_allow = { http: allowed.status };
if (allowed.status < 300) await waitFor(async () => terminal((await api("GET", `/heartbeat-runs/${allowed.body.id}`)).body), "idle run");
check("budget applies only when usage is priced: 'block' refuses unpriced hermes runs, 'allow' admits them", blocked.status === 409 && allowed.status < 300,
  `block=${blocked.status} allow=${allowed.status}`);

// ---- 2. hermes_local ---------------------------------------------------------------------------
say("\n[2] hermes_local");
// Without any provider key the env test returns "warn" (hermes_no_api_keys) and Paperclip never marks the agent
// ready (harness verification refuses warn without a hello probe). The stub model needs no key, so a dummy
// placeholder satisfies the check; a real deployment would bind a real key as a company secret.
const LOCAL_MODEL = process.env.HERMES_MODEL || "erptek-stub-1"; // the profile's configured model; "auto" makes the env test warn (provider unknown)
const PLACEHOLDER_KEY = { OPENAI_API_KEY: "stub-placeholder-not-a-secret" };
const localHome = join(HERMES_HOME, "profiles", PROFILE);
const venvBin = dirname(HERMES_BIN);
// The environment test runs `<command> --version` with the SERVER's PATH and ignores adapterConfig.env.PATH,
// so a PATH override in the adapter config does not satisfy it; an absolute `hermesCommand` does.
const noPath = await api("POST", `/companies/${CID}/adapters/hermes_local/test-environment`, { adapterConfig: { model: LOCAL_MODEL, provider: "auto", env: { PATH: `${venvBin}:/usr/local/bin:/usr/bin:/bin` } } });
const withPath = await api("POST", `/companies/${CID}/adapters/hermes_local/test-environment`, { adapterConfig: { model: LOCAL_MODEL, provider: "auto", hermesCommand: HERMES_BIN, env: { HERMES_HOME: localHome, ...PLACEHOLDER_KEY } } });
const codes = (r) => (r.body.checks || []).map((c) => `${c.level}:${c.code}`).join(",");
say(`    env.PATH only: ${noPath.body.status} [${codes(noPath)}]`);
say(`    with absolute hermesCommand: ${withPath.body.status} [${codes(withPath)}]`);
evidence.steps.local_env_test = { without: { status: noPath.body.status, codes: codes(noPath) }, with: { status: withPath.body.status, checks: (withPath.body.checks || []).map((c) => ({ level: c.level, code: c.code, message: redact(c.message).slice(0, 200) })) } };
const lcfg = { model: LOCAL_MODEL, provider: "auto", hermesCommand: HERMES_BIN, timeoutSec: 120, persistSession: false, env: { PATH: `${venvBin}:/usr/local/bin:/usr/bin:/bin`, HERMES_HOME: localHome, ...PLACEHOLDER_KEY } };
const local = await ensureAgent(CID, { name: "Staff brain (local)", role: "researcher", reportsTo: controller?.id ?? null, adapterType: "hermes_local", adapterConfig: lcfg });
say(`    agent status=${local.status} lifecycle=${local.lifecycleState}`);
check("hermes_local environment test passes with an absolute hermesCommand", withPath.body.status !== "fail", `${withPath.body.status}`);
if (local.status !== "paused") {
  const q3 = await issueAndWait(CID, local, `Answer: Can distributors return unopened stock? [local ${RUN}]`);
  cleanup.push(q3.issue.id);
  const log3 = q3.run ? await runLog(q3.run.id) : "(no run)";
  say(`    local run status=${q3.run?.status} error=${redact(q3.run?.error ?? "-")} comments=${q3.comments.length}`);
  say(log3.split("\n").filter(Boolean).slice(0, 25).map((l) => "    | " + l.slice(0, 200)).join("\n"));
  evidence.steps.local_run = { status: q3.run?.status, error: redact(q3.run?.error ?? ""), log: log3.split("\n").filter(Boolean).slice(0, 40) };
  check("hermes_local run completed and its output contains the cited KB answer", q3.run?.status === "succeeded" && log3.includes(CITATION), q3.run?.status);
} else {
  check("hermes_local agent became ready", false, `status=${local.status} lifecycle=${local.lifecycleState} ${local.lifecycleError ?? ""}`);
}

for (const id of cleanup) await api("PATCH", `/issues/${id}`, { status: "cancelled", comment: "roundtrip cleanup" });
const failed = results.filter((r) => !r.ok);
mkdirSync(join(here, "evidence"), { recursive: true });
evidence.results = results;
writeFileSync(join(here, "evidence", "hermes-roundtrip.json"), redact(JSON.stringify(evidence, null, 2)));
say(`\nSUMMARY: ${results.length - failed.length}/${results.length} checks passed${failed.length ? " -- FAILED: " + failed.map((f) => f.name).join("; ") : ""}`);
process.exit(failed.length ? 1 : 0);
