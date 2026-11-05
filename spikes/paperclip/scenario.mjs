#!/usr/bin/env node
// EAO-2 scenario: exercises Paperclip's control-plane features through its REST API.
// Re-runnable: company/agents are reused by name, goals/issues are created per run.
//   PAPERCLIP_URL (default http://127.0.0.1:3100)   expects deployment mode local_trusted
// Writes machine-readable evidence to evidence/last-run.json and exits non-zero on failure.
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const BASE = (process.env.PAPERCLIP_URL || "http://127.0.0.1:3100").replace(/\/$/, "");
const AGENT_SCRIPT = join(here, "agents", "fake_agent.mjs");
const RUN = new Date().toISOString().replace(/[-:T]/g, "").slice(0, 14); // e.g. 20261105061500
const T0 = new Date().toISOString();
const evidence = { run: RUN, base: BASE, steps: {} };
const results = [];

async function api(method, path, body, headers = {}) {
  const res = await fetch(`${BASE}/api${path}`, {
    method,
    headers: { "content-type": "application/json", ...headers },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await res.text();
  let json;
  try { json = text ? JSON.parse(text) : null; } catch { json = { raw: text }; }
  return { status: res.status, body: json };
}
const must = async (method, path, body) => {
  const r = await api(method, path, body);
  if (r.status >= 300) throw new Error(`${method} ${path} -> ${r.status} ${JSON.stringify(r.body).slice(0, 500)}`);
  return r.body;
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const say = (...a) => console.log(...a);
function check(name, ok, detail = "") {
  results.push({ name, ok: !!ok, detail });
  say(`  ${ok ? "PASS" : "FAIL"}  ${name}${detail ? "  -- " + detail : ""}`);
}
const list = (b) => (Array.isArray(b) ? b : b?.issues || b?.items || b?.runs || []);

async function waitFor(fn, what, timeoutMs = 90000) {
  const t0 = Date.now();
  for (;;) {
    const v = await fn();
    if (v) return v;
    if (Date.now() - t0 > timeoutMs) throw new Error(`timeout waiting for ${what}`);
    await sleep(1000);
  }
}
async function waitAgentIdle(companyId, agentId) {
  await sleep(500);
  await waitFor(async () => {
    const runs = list((await api("GET", `/companies/${companyId}/heartbeat-runs?agentId=${agentId}&limit=20`)).body);
    return runs.every((r) => !["queued", "running"].includes(r.status));
  }, `agent ${agentId} idle`);
}
async function waitRun(runId) {
  return waitFor(async () => {
    const r = (await api("GET", `/heartbeat-runs/${runId}`)).body;
    return r && !["queued", "running"].includes(r.status) ? r : null;
  }, `run ${runId}`);
}
async function latestRun(companyId, agentId) {
  const runs = list((await api("GET", `/companies/${companyId}/heartbeat-runs?agentId=${agentId}&limit=5`)).body);
  return runs[0];
}
async function runLog(runId) {
  const r = await api("GET", `/heartbeat-runs/${runId}/log`);
  const content = r.body?.content || "";
  return content.split("\n").filter(Boolean).map((l) => { try { return JSON.parse(l).chunk; } catch { return l; } }).join("");
}
async function ensureAgent(companyId, spec) {
  const agents = list((await api("GET", `/companies/${companyId}/agents`)).body);
  let a = agents.find((x) => x.name === spec.name && x.status !== "terminated");
  if (!a) a = await must("POST", `/companies/${companyId}/agents`, spec);
  else a = await must("PATCH", `/agents/${a.id}`, { adapterConfig: spec.adapterConfig, reportsTo: spec.reportsTo ?? null });
  await waitFor(async () => {
    const cur = await must("GET", `/agents/${a.id}`);
    return cur.lifecycleState === "ready" && cur.status !== "paused";
  }, `agent ${spec.name} ready`);
  return must("GET", `/agents/${a.id}`);
}
const adapterConfig = (name, role, extraEnv = {}) => ({
  command: "node",
  args: [AGENT_SCRIPT],
  cwd: here,
  timeoutSec: 60,
  env: { FAKE_NAME: name, FAKE_ROLE: role, FAKE_IMPLEMENTER_NAME: "Implementer", ...extraEnv },
});
const setEnv = async (agent, extraEnv) =>
  must("PATCH", `/agents/${agent.id}`, { adapterConfig: adapterConfig(agent.name, agent.adapterConfig.env.FAKE_ROLE, extraEnv) });

// ---------------------------------------------------------------------------
say(`Paperclip scenario ${RUN} against ${BASE}`);
const health = (await api("GET", "/health")).body;
evidence.health = { version: health.version, deploymentMode: health.deploymentMode, exposure: health.deploymentExposure };
say(`server version ${health.version}, mode ${health.deploymentMode}/${health.deploymentExposure}`);
check("server is local_trusted (scenario precondition)", health.deploymentMode === "local_trusted");

// 1. company + agents + reporting line ---------------------------------------
say("\n[1] company, agents, reporting line");
const companies = list((await api("GET", "/companies")).body);
let company = companies.find((c) => c.name === "ERPTEK Delivery" && c.status !== "archived");
company ||= await must("POST", "/companies", { name: "ERPTEK Delivery", description: "EAO-2 pilot company (fake agents)" });
const CID = company.id;
await must("PATCH", `/companies/${CID}`, { requireBoardApprovalForNewAgents: false });
const controller = await ensureAgent(CID, { name: "Controller", role: "ceo", title: "Controller", capabilities: "Delegates work",
  adapterType: "process", adapterConfig: adapterConfig("Controller", "controller") });
const implementer = await ensureAgent(CID, { name: "Implementer", role: "engineer", title: "Implementer", capabilities: "Does work",
  reportsTo: controller.id, adapterType: "process", adapterConfig: adapterConfig("Implementer", "implementer") });
const org = (await api("GET", `/companies/${CID}/org`)).body;
evidence.steps.org = org;
const flat = JSON.stringify(org);
check("company ERPTEK Delivery exists", !!CID, `id=${CID} prefix=${company.issuePrefix}`);
check("reporting line Controller -> Implementer", implementer.reportsTo === controller.id && flat.includes("Implementer"),
  `Implementer.reportsTo=${implementer.reportsTo === controller.id ? "Controller" : implementer.reportsTo}`);

// 2. goal + issue + delegation + checkout/comment/in_review -------------------
say("\n[2] goal, issue, delegation, heartbeat work");
const goal = await must("POST", `/companies/${CID}/goals`, { title: `Pilot goal ${RUN}`, description: "Prove the control plane", level: "company", status: "active" });
const parent = await must("POST", `/companies/${CID}/issues`, {
  title: `Pilot task ${RUN}`, description: "Controller delegates to Implementer", status: "todo", priority: "high",
  goalId: goal.id, assigneeAgentId: controller.id });
say(`  goal ${goal.id}  issue ${parent.identifier}`);
const child = await waitFor(async () => {
  const kids = list((await api("GET", `/companies/${CID}/issues?parentId=${parent.id}`)).body).filter((k) => k.parentId === parent.id);
  return kids[0];
}, "Controller to delegate (child issue)");
check("Controller woke on assignment and delegated a child issue", !!child, `${child.identifier} assignee=Implementer:${child.assigneeAgentId === implementer.id}`);
const inReview = await waitFor(async () => {
  const i = (await api("GET", `/issues/${child.id}`)).body;
  return i.status === "in_review" ? i : null;
}, "Implementer to move child to in_review");
const comments = list((await api("GET", `/issues/${child.id}/comments`)).body);
check("Implementer checked out, commented, moved issue to in_review", inReview.status === "in_review" && comments.length >= 1,
  `status=${inReview.status} comments=${comments.length}`);
await waitAgentIdle(CID, implementer.id); await waitAgentIdle(CID, controller.id);
const implRun = await latestRun(CID, implementer.id);
const implLog = await runLog(implRun.id);
evidence.steps.implementer_run_log = implLog.split("\n").filter((l) => l.startsWith("[Implementer]"));
say(implLog.split("\n").filter((l) => l.startsWith("[Implementer]")).map((l) => "    " + l).join("\n"));
check("Implementer checkout call returned 200", /checkout \S+ -> HTTP 200/.test(implLog));

// 3. atomic checkout -------------------------------------------------------
say("\n[3] atomic checkout");
async function grab(agent, issueId) {
  await setEnv(agent, { FAKE_GRAB_ISSUE_ID: issueId });
  const r = await must("POST", `/agents/${agent.id}/heartbeat/invoke`);
  return r;
}
async function grabResult(agent, run) {
  await waitRun(run.id);
  const log = await runLog(run.id);
  const m = log.match(/GRAB_RESULT (\S+) (\d+) (.*)/);
  return m ? { agent: m[1], status: Number(m[2]), body: m[3] } : { agent: agent.name, status: null, body: log.slice(-300) };
}
// 3a. steal: the Implementer checks an issue out and keeps it (FAKE_HOLD); the Controller tries to take it
await setEnv(implementer, { FAKE_HOLD: "1" });
const held = await must("POST", `/companies/${CID}/issues`, { title: `Held task ${RUN}`, status: "todo", goalId: goal.id, assigneeAgentId: implementer.id });
await waitFor(async () => (await api("GET", `/issues/${held.id}`)).body.status === "in_progress", "held issue checked out", 60000);
await waitAgentIdle(CID, implementer.id);
const heldNow = (await api("GET", `/issues/${held.id}`)).body;
say(`    ${held.identifier} is ${heldNow.status}, assigneeAgentId=Implementer:${heldNow.assigneeAgentId === implementer.id}`);
await setEnv(implementer, {});
const stealRun = await grab(controller, held.id);
const steal = await grabResult(controller, stealRun);
evidence.steps.checkout_steal = steal;
say(`    Controller tries to check out ${held.identifier} (owned by Implementer): HTTP ${steal.status}\n    ${steal.body}`);
check("second checkout of an owned issue is refused with 409", steal.status === 409, `HTTP ${steal.status}`);
// 3b. race: two agents check out the same unassigned issue at the same moment
const loose = await must("POST", `/companies/${CID}/issues`, { title: `Race task ${RUN}`, status: "todo", goalId: goal.id });
const [runC, runI] = await Promise.all([grab(controller, loose.id), grab(implementer, loose.id)]);
const [rc, ri] = await Promise.all([grabResult(controller, runC), grabResult(implementer, runI)]);
evidence.steps.checkout_race = [rc, ri];
say(`    race on ${loose.identifier}: Controller=${rc.status}  Implementer=${ri.status}`);
check("race: exactly one winner (200) and one 409", [rc.status, ri.status].sort().join() === "200,409", `${rc.status}/${ri.status}`);
await setEnv(controller, {}); await setEnv(implementer, {});

// 4. approval gates --------------------------------------------------------
say("\n[4] approval gates");
// 4a. execution-policy approval stage: the agent cannot mark the issue done; the board must approve
const gated = await must("POST", `/companies/${CID}/issues`, {
  title: `Gated task ${RUN}`, status: "todo", goalId: goal.id, assigneeAgentId: implementer.id,
  executionPolicy: { mode: "normal", commentRequired: true, stages: [
    { type: "approval", approvalsNeeded: 1, participants: [{ type: "user", userId: "local-board" }] } ] } });
// the fake agent sets status=done when an executionPolicy exists; the runtime must intercept it
const pending = await waitFor(async () => {
  const i = (await api("GET", `/issues/${gated.id}`)).body;
  return i.executionState?.status === "pending" ? i : null;
}, "execution policy to hold the issue", 60000);
await waitAgentIdle(CID, implementer.id);
const held2 = (await api("GET", `/issues/${gated.id}`)).body;
evidence.steps.approval_gate_blocked = { status: held2.status, executionState: held2.executionState };
say(`    agent asked for 'done' -> issue status=${held2.status}, executionState.status=${held2.executionState?.status}, stage=${held2.executionState?.currentStageType}`);
check("approval stage blocks the agent's 'done' (stays in_review/pending)", held2.status !== "done" && held2.executionState?.status === "pending", `status=${held2.status}`);
const released = await api("PATCH", `/issues/${gated.id}`, { status: "done", comment: "Board approves." });
const after = (await api("GET", `/issues/${gated.id}`)).body;
evidence.steps.approval_gate_released = { http: released.status, status: after.status, executionState: after.executionState };
say(`    board PATCH done -> HTTP ${released.status}; issue status=${after.status}, executionState.status=${after.executionState?.status}`);
check("board approval releases the issue to done", after.status === "done" && after.executionState?.status === "completed", `status=${after.status}`);
// 4b. hire approval: new agents wait for board approval
await must("PATCH", `/companies/${CID}`, { requireBoardApprovalForNewAgents: true });
const hire = await must("POST", `/companies/${CID}/agent-hires`, {
  name: `Reviewer ${RUN}`, role: "qa", reportsTo: controller.id, capabilities: "Reviews", adapterType: "process",
  adapterConfig: adapterConfig(`Reviewer ${RUN}`, "implementer"), budgetMonthlyCents: 0 });
const hireId = hire.agent?.id || hire.agentId;
const approval = hire.approval || list((await api("GET", `/companies/${CID}/approvals?status=pending`)).body).find((a) => a.type === "hire_agent");
const before = (await api("GET", `/agents/${hireId}`)).body;
const blockedInvoke = await api("POST", `/agents/${hireId}/heartbeat/invoke`);
evidence.steps.hire_blocked = { agentStatus: before.status, approvalStatus: approval?.status, invokeHttp: blockedInvoke.status, invokeBody: blockedInvoke.body };
say(`    hire requested: agent status=${before.status}, approval=${approval?.id} (${approval?.status}); invoke -> HTTP ${blockedInvoke.status} ${JSON.stringify(blockedInvoke.body).slice(0, 160)}`);
check("hire is blocked pending approval (status pending_approval, invoke refused)", before.status === "pending_approval" && blockedInvoke.status >= 400, `status=${before.status} invoke=${blockedInvoke.status}`);
const appr = await api("POST", `/approvals/${approval.id}/approve`, { decisionNote: "Approved by board (scenario)." });
await sleep(1000);
const afterHire = (await api("GET", `/agents/${hireId}`)).body;
evidence.steps.hire_released = { http: appr.status, agentStatus: afterHire.status };
say(`    board approves -> HTTP ${appr.status}; agent status=${afterHire.status}`);
check("board approval activates the hired agent", appr.status < 300 && afterHire.status !== "pending_approval", `status=${afterHire.status}`);
await must("PATCH", `/companies/${CID}`, { requireBoardApprovalForNewAgents: false });
await api("POST", `/agents/${hireId}/terminate`); // keep the roster clean between runs

// 5. budget ----------------------------------------------------------------
say("\n[5] budget");
const metered = await ensureAgent(CID, { name: `Metered ${RUN}`, role: "engineer", reportsTo: controller.id, adapterType: "process",
  adapterConfig: adapterConfig(`Metered ${RUN}`, "metered", { FAKE_COST_CENTS: "3" }) });
const pol = await must("POST", `/companies/${CID}/budgets/policies`, {
  scopeType: "agent", scopeId: metered.id, amount: 5, hardStopEnabled: true, unpricedUsagePolicy: "allow" });
say(`    budget policy: ${pol.amount} cents/month, hardStop=${pol.hardStopEnabled}; each fake run reports 3 cents`);
const trail = [];
for (let n = 1; n <= 3; n++) {
  const inv = await api("POST", `/agents/${metered.id}/heartbeat/invoke`);
  if (inv.status < 300) { await waitRun(inv.body.id); await sleep(1500); }
  const cur = (await api("GET", `/agents/${metered.id}`)).body;
  const row = { invocation: n, invokeHttp: inv.status, error: inv.status >= 300 ? inv.body?.error : undefined,
    agentStatus: cur.status, pauseReason: cur.pauseReason, spentCents: cur.spentMonthlyCents, budgetCents: cur.budgetMonthlyCents };
  trail.push(row); say("    " + JSON.stringify(row));
}
evidence.steps.budget = trail;
check("run 1 and 2 accepted, usage recorded", trail[0].invokeHttp < 300 && trail[1].invokeHttp < 300 && trail[1].spentCents >= 5, `spent=${trail[1].spentCents}c`);
check("agent paused at the limit (pauseReason=budget)", trail[1].agentStatus === "paused" && trail[1].pauseReason === "budget");
check("3rd invocation refused (409)", trail[2].invokeHttp === 409, `HTTP ${trail[2].invokeHttp} ${trail[2].error || ""}`);
const costs = (await api("GET", `/companies/${CID}/costs/by-agent`)).body;
evidence.steps.costs_by_agent = costs;

// 6. activity log ----------------------------------------------------------
say("\n[6] activity log");
const act = list((await api("GET", `/companies/${CID}/activity?limit=1000`)).body).filter((e) => e.createdAt >= T0);
say(`    ${act.length} activity entries since this run started`);
const counts = {};
for (const e of act) counts[e.action] = (counts[e.action] || 0) + 1;
evidence.steps.activity_counts = counts;
say("    " + Object.entries(counts).sort().map(([k, v]) => `${k}=${v}`).join("  "));
const want = ["company.updated", "agent.updated", "goal.created", "issue.created", "issue.checked_out", "issue.comment_added", "issue.updated", "heartbeat.invoked", "approval.created", "approval.approved", "agent.hire_created", "cost.reported", "budget.policy_upserted", "budget.hard_threshold_crossed"];
const have = Object.keys(counts);
const missing = want.filter((w) => !have.some((h) => h === w));
check("activity log has entries for every action above", missing.length === 0, missing.length ? `missing: ${missing.join(",")}` : `${want.length} expected actions present`);
evidence.steps.activity_sample = act.slice(0, 12).map((e) => ({ at: e.createdAt, actor: `${e.actorType}:${e.actorId?.slice(0, 8)}`, action: e.action, entity: `${e.entityType}:${e.entityId?.slice(0, 8)}` }));

// cleanup so re-runs start tidy: park leftovers from the checkout demo, retire the metered agent
for (const id of [held.id, loose.id]) await api("PATCH", `/issues/${id}`, { status: "cancelled", comment: "scenario cleanup" });
await api("POST", `/agents/${metered.id}/terminate`);

// summary ------------------------------------------------------------------
const failed = results.filter((r) => !r.ok);
evidence.results = results;
mkdirSync(join(here, "evidence"), { recursive: true });
writeFileSync(join(here, "evidence", "last-run.json"), JSON.stringify(evidence, null, 2));
say(`\nSUMMARY: ${results.length - failed.length}/${results.length} checks passed${failed.length ? " -- FAILED: " + failed.map((f) => f.name).join("; ") : ""}`);
process.exit(failed.length ? 1 : 0);
