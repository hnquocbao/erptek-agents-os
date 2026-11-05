// Deterministic fake agent for the Paperclip `process` adapter. No LLM involved.
// Behaviour is chosen by FAKE_ROLE (set in the agent's adapterConfig.env):
//   controller  - delegates: for each assigned `todo` issue without a child, creates a
//                 child issue for the Implementer and comments on the parent.
//   (any role)  - if FAKE_GRAB_ISSUE_ID is set, the run ONLY attempts to check out that
//                 issue and prints "GRAB_RESULT <http status> <body>" (used to prove
//                 atomic checkout: steal from owner, and a two-agent race).
//   implementer - checkout -> comment -> (optionally report cost) -> in_review
//   metered     - like implementer but reports FAKE_COST_CENTS on every run and
//                 never touches status beyond checkout/comment (for the budget demo)
import { api, env, log } from "./lib.mjs";

const role = env.FAKE_ROLE || "implementer";
const me = env.PAPERCLIP_AGENT_ID;
const company = env.PAPERCLIP_COMPANY_ID;
log(`woke: role=${role} reason=${env.PAPERCLIP_WAKE_REASON} task=${env.PAPERCLIP_TASK_ID} run=${env.PAPERCLIP_RUN_ID}`);

async function reportCost(cents, note) {
  if (!cents) return;
  const r = await api("POST", `/companies/${company}/cost-events`, {
    agentId: me, provider: "fake", model: "deterministic-v1",
    inputTokens: 1000, outputTokens: 200, costCents: Number(cents),
    occurredAt: new Date().toISOString(), heartbeatRunId: env.PAPERCLIP_RUN_ID,
  });
  log(`cost-event ${cents}c ${note || ""} -> HTTP ${r.status} ${r.status >= 300 ? JSON.stringify(r.body).slice(0, 300) : ""}`);
}

async function inbox(statuses) {
  const r = await api("GET", `/companies/${company}/issues?assigneeAgentId=${me}&status=${statuses}`);
  if (r.status !== 200) { log("inbox failed", r.status, JSON.stringify(r.body)); return []; }
  return Array.isArray(r.body) ? r.body : (r.body.issues || r.body.items || []);
}

async function implement(issue) {
  const co = await api("POST", `/issues/${issue.id}/checkout`, {
    agentId: me, expectedStatuses: ["todo", "backlog", "blocked", "in_review", "in_progress"],
  });
  log(`checkout ${issue.identifier} -> HTTP ${co.status}`);
  if (co.status === 409) { log("409: not mine, skipping (never retry)"); return; }
  if (co.status >= 300) { log("checkout error", JSON.stringify(co.body)); process.exitCode = 1; return; }
  const c = await api("POST", `/issues/${issue.id}/comments`, {
    body: `Fake ${role} here. Working on **${issue.title}** (run \`${env.PAPERCLIP_RUN_ID}\`).`,
  });
  log(`comment -> HTTP ${c.status}`);
  await reportCost(env.FAKE_COST_CENTS, "(per-run usage)");
  if (role === "metered" || env.FAKE_HOLD) return; // leave in_progress (metered: only the budget matters; FAKE_HOLD: keep the checkout)
  // Paperclip refuses agent-authored `in_review` unless a review path exists, so the issue is
  // handed to a human reviewer (board user) in the same PATCH. Issues that carry an
  // executionPolicy are instead completed with `done`; the runtime intercepts that and
  // routes the issue to the policy's review/approval stage.
  const gated = issue.executionPolicy?.stages?.length;
  const p = await api("PATCH", `/issues/${issue.id}`, gated
    ? { status: "done", comment: "Work finished; requesting the policy stage (approval)." }
    : { status: "in_review", assigneeAgentId: null, assigneeUserId: env.FAKE_REVIEWER_USER_ID || "local-board",
        comment: "Done (deterministically). Moving to in_review, assigned to the human reviewer." });
  log(`PATCH ${gated ? "done" : "in_review"} -> HTTP ${p.status} ${p.status >= 300 ? JSON.stringify(p.body) : ""}`);
}

if (env.FAKE_GRAB_ISSUE_ID) {
  const r = await api("POST", `/issues/${env.FAKE_GRAB_ISSUE_ID}/checkout`, {
    agentId: me, expectedStatuses: ["todo", "backlog", "blocked", "in_review"],
  });
  console.log(`GRAB_RESULT ${env.FAKE_NAME} ${r.status} ${JSON.stringify(r.body).slice(0, 400)}`);
} else if (role === "controller") {
  const mine = await inbox("todo,in_progress");
  for (const issue of mine) {
    if (issue.parentId) continue;
    const impl = (await api("GET", `/companies/${company}/agents`)).body.find((a) => a.name === env.FAKE_IMPLEMENTER_NAME);
    if (!impl) { log("no implementer found"); continue; }
    const kids = (await api("GET", `/companies/${company}/issues?parentId=${issue.id}`)).body;
    const have = (Array.isArray(kids) ? kids : []).filter((k) => k.parentId === issue.id);
    if (have.length) { log(`already delegated ${issue.identifier}`); continue; }
    const kid = await api("POST", `/companies/${company}/issues`, {
      title: `[impl] ${issue.title}`, description: "Delegated by Controller (fake).", status: "todo",
      priority: "high", parentId: issue.id, goalId: issue.goalId, projectId: issue.projectId,
      assigneeAgentId: impl.id,
    });
    log(`delegated -> child ${kid.body?.identifier} to Implementer: HTTP ${kid.status}`);
    await api("POST", `/issues/${issue.id}/comments`, { body: `Delegated to Implementer as ${kid.body?.identifier}.` });
  }
} else {
  const mine = await inbox("todo,in_progress");
  if (env.PAPERCLIP_TASK_ID) mine.sort((a) => (a.id === env.PAPERCLIP_TASK_ID ? -1 : 1));
  for (const issue of mine.slice(0, 1)) await implement(issue);
  if (!mine.length) { log("nothing to do"); await reportCost(env.FAKE_COST_CENTS, "(idle heartbeat)"); }
}
