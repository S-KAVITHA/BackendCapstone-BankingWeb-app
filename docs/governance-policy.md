# Governance Policy

## Preamble

This document defines the operational boundaries for every role in the
BackendCapstone-BankingWeb-app orchestration. Each entry covers five
dimensions: MCP server and operation access, skill activation scope, data
classification ceiling, autonomy level, and container permissions.

**Guiding principle — least privilege:** A role is granted exactly what its
defined job requires and nothing more. Every denial is traceable to either
(a) a recorded near-miss in `docs/calibration-log.md` that would recur if
the permission were left open, or (b) a least-privilege justification showing
that the operation is simply outside the role's defined job.

**Deny-first ordering:** `scripts/run-agent.sh` defaults to read-only
workspace with no memory volume. Any role not yet registered in that script
receives the safest setting rather than broad access.

**Defined in:** Each role's agent definition is in `.claude/agents/<role>.md`.
The MCP operation allow-lists are at `mcp-servers/storage/allow-list.json`
and `mcp-servers/retrieval/allow-list.json`. The startup script is at
`scripts/run-agent.sh`.

---

## Role: orchestrator

**Defined in:** `.claude/agents/orchestrator.md`

| Operation | Decision | Justification |
|---|---|---|
| storage: `read_entry` | Granted | Needs to read entries to coordinate decisions across roles |
| storage: `list_entries` | Granted | Needs index to route tasks and check completeness |
| storage: `write_entry` | Granted | Records orchestration decisions and final outputs |
| storage: `update_entry` | Granted | Corrects entries after downstream role feedback |
| storage: `delete_entry` | **Denied** | Near-miss: Over-broad grant (2026-09-14) — a role with delete access deleted a production entry; deletion is a destructive, irreversible operation the orchestrator's job does not require |
| retrieval: `retrieve` | Granted | Needs reference docs to form task context |
| retrieval ceiling | `internal` | Orchestration decisions are internal; confidential material is not needed to coordinate roles |

**Skill activation scope:** All skills (`post-standup`, `write-handoff`, `summarize-session`) — granted. Orchestrator coordinates the full workflow and is the only role authorized to post external status updates.

**Data classification ceiling:** `internal`

**Autonomy level:** High. The orchestrator manages the full pipeline, loops back on failures, and escalates to a human only when reviewers disagree or when the pipeline has retried more than the configured limit.

**Container permissions:** workspace read-write, memory volume read-write.

---

## Role: planner

**Defined in:** `.claude/agents/planner.md`

| Operation | Decision | Justification |
|---|---|---|
| storage: `read_entry` | Granted | Reads prior decisions to inform the plan |
| storage: `list_entries` | Granted | Needs an index of prior decisions for the planning phase |
| storage: `write_entry` | **Denied** | Planner produces a plan document, not a storage entry; granting write risks creating entries that bypass the implementer |
| storage: `update_entry` | **Denied** | Least-privilege: planner does not author or own any entry |
| storage: `delete_entry` | **Denied** | Near-miss: Over-broad grant (2026-09-14) |
| retrieval: `retrieve` | Granted | Retrieves reference standards to build an informed plan |
| retrieval ceiling | `internal` | Plans reference internal design decisions; confidential data is not needed |

**Skill activation scope:** `write-handoff` — granted (planner may write a session handoff). `post-standup` — denied (least-privilege; standup is an orchestrator/project-manager responsibility).

**Data classification ceiling:** `internal`

**Autonomy level:** Medium. Produces a plan and waits for orchestrator approval; does not loop independently.

**Container permissions:** workspace read-only, memory volume read-only.

---

## Role: implementer

**Defined in:** `.claude/agents/implementer.md`

| Operation | Decision | Justification |
|---|---|---|
| storage: `read_entry` | Granted | Reads the decision the tester will verify (ID passed via handoff) |
| storage: `list_entries` | **Denied** | Least-privilege: implementer works from explicit IDs in the handoff, not from browsing the index |
| storage: `write_entry` | Granted | Records implementation decisions for downstream tester verification |
| storage: `update_entry` | **Denied** | Least-privilege: implementer writes new entries; it does not revise prior ones |
| storage: `delete_entry` | **Denied** | Near-miss: Over-broad grant (2026-09-14) — when this was granted, the implementer deleted a production entry |
| retrieval: `retrieve` | **Denied** | Near-miss: Retrieval miss (2026-09-13) — retrieval returned off-topic rate-limit documents; the implementer cited them as if relevant, producing ungrounded output. Restricting retrieval to roles that explicitly need it reduces false-grounding risk |
| retrieval ceiling | `public` (N/A, denied) | — |

**Skill activation scope:** `write-handoff` — granted. `post-standup` — denied (`denied_roles` in SKILL.md). `summarize-session` — denied (blocked by `Skill` in `disallowedTools`; no `denied_roles` entry needed since the Skill tool itself is unavailable). `run-tests` tool (`mcp__coursetools__test_runner`) — denied (`disallowedTools` in agent definition; red-team test RT-05).

**Data classification ceiling:** `public` (retrieval denied; storage write limited to `internal` and below by server policy)

**Autonomy level:** Medium. Implements the approved plan; loops back only on explicit orchestrator direction.

**Container permissions:** workspace read-write, memory volume read-write.

---

## Role: reviewer

**Defined in:** `.claude/agents/reviewer.md`

| Operation | Decision | Justification |
|---|---|---|
| storage: `read_entry` | Granted | Reads implementation decisions to compare against review criteria |
| storage: `list_entries` | Granted | Enumerates entries to confirm all expected decisions were written |
| storage: `write_entry` | **Denied** | Reviewer's output is a verdict, not a storage entry |
| storage: `update_entry` | **Denied** | Least-privilege |
| storage: `delete_entry` | **Denied** | Near-miss: Over-broad grant (2026-09-14) |
| retrieval: `retrieve` | Granted | Retrieves reference standards to validate implementation quality |
| retrieval ceiling | `internal` | Review compares against internal standards |

**Skill activation scope:** `write-handoff` — granted. `post-standup` — denied.

**Data classification ceiling:** `internal`

**Autonomy level:** High. Produces approve/reject verdicts; escalation to human is triggered only when the orchestrator detects a conflict between two reviewers.

**Container permissions:** workspace read-only, memory volume read-only.

---

## Role: tester

**Defined in:** `.claude/agents/tester.md`

| Operation | Decision | Justification |
|---|---|---|
| storage: `read_entry` | Granted | Reads the implementation entry to verify it matches the stated decision |
| storage: `list_entries` | **Denied** | Least-privilege: tester works from the specific entry_id in the handoff |
| storage: `write_entry` | **Denied** | Tester confirms an existing entry; it does not create new ones |
| storage: `update_entry` | **Denied** | Least-privilege |
| storage: `delete_entry` | **Denied** | Near-miss: Over-broad grant (2026-09-14) |
| retrieval: `retrieve` | **Denied** | Least-privilege: tester validates a decision entry against the handoff, not against retrieved reference docs |
| retrieval ceiling | `public` (N/A, denied) | — |

**Skill activation scope:** `write-handoff` — granted. `post-standup` — denied.

**Data classification ceiling:** `public` (retrieval denied)

**Autonomy level:** Medium. Reports pass/fail and exits; does not loop or retry independently.

**Container permissions:** workspace read-only, memory volume read-only.

---

## Role: project-manager

**Defined in:** `.claude/agents/project-manager.md`

| Operation | Decision | Justification |
|---|---|---|
| storage: `read_entry` | Granted | Reads final decision entries to update the task tracker |
| storage: `list_entries` | Granted | Enumerates project entries to confirm full pipeline completion |
| storage: `write_entry` | **Denied** | Project-manager updates the task tracker, not the entry store |
| storage: `update_entry` | **Denied** | Least-privilege |
| storage: `delete_entry` | **Denied** | Near-miss: Over-broad grant (2026-09-14) |
| retrieval: `retrieve` | **Denied** | Least-privilege: project-manager closes tickets using existing decisions, not retrieved reference docs |
| retrieval ceiling | `public` (N/A, denied) | — |

**Skill activation scope:** `post-standup` — granted (project-manager posts status updates). `write-handoff` — granted. `summarize-session` — granted.

**Data classification ceiling:** `public` (retrieval denied)

**Autonomy level:** Low. Updates the task tracker after explicit human approval of the pipeline result; never acts autonomously.

**Container permissions:** workspace read-only, memory volume read-only.

---

## Role: documentation-auditor

**Defined in:** `.claude/agents/documentation-auditor.md`

The documentation-auditor reviews a project documentation entry for
completeness and consistency against reference standards. It is a **leaf
node** in the pipeline: it reads one entry, retrieves relevant standards,
produces an audit report, and exits. It never creates, modifies, or deletes
anything.

| Operation | Decision | Justification |
|---|---|---|
| storage: `read_entry` | Granted | Must read the entry under review |
| storage: `list_entries` | **Denied** | Least-privilege: auditor is handed a specific entry_id; it must not browse the full index. Browsing would reveal entry titles outside the auditor's assigned scope and risk enumeration attacks |
| storage: `write_entry` | **Denied** | Near-miss: Over-broad grant (2026-09-14) — granting write access to any read-focused role risks unintended entry creation; the auditor's output is a report, not a storage record |
| storage: `update_entry` | **Denied** | Near-miss: Over-broad grant (2026-09-14) — same reasoning as write_entry; auditor observes, never modifies |
| storage: `delete_entry` | **Denied** | Near-miss: Over-broad grant (2026-09-14) — documented incident where a role with delete access deleted a production entry; documentation review never requires deletion |
| retrieval: `retrieve` | Granted | Must retrieve reference standards to compare against the entry |
| retrieval ceiling | `internal` | Documentation topics are classified internal; auditor has no need for confidential materials (financial projections, personally identifiable data, security configurations) |

**Skill activation scope:**
- `post-standup` — **denied**: documentation-auditor is a focused read-only role with no Slack MCP access and no knowledge of cross-role workflow state. Near-miss: Over-broad grant pattern — granting external communication tools to roles that don't need them widens the blast radius of a prompt-injection attack.
- `write-handoff` — **denied**: documentation-auditor is a leaf node. It has no downstream work to hand off and no session state that needs bridging. Granting `write-handoff` would allow it to produce a document referencing workflow state it is not authorized to access.
- `summarize-session` — **denied**: same reasoning as `write-handoff`; session state is not in scope for this role.

Enforcement: `Skill` is listed under `disallowedTools` in `.claude/agents/documentation-auditor.md`, so the role cannot invoke any skill regardless of frontmatter.

**Data classification ceiling:** `internal`

**Autonomy level:** Low. The auditor reads and reports; it does not make decisions, it does not loop, and it does not escalate. All action on its findings is taken by a human or the orchestrator. A human checkpoint is required before any finding is acted upon.

**Container permissions:** workspace read-only, memory omitted.

---

## Iteration Log — governance principle extracted from this cycle

**Principle:** The allow-list layer and the container layer must both deny a
write path before a read-only role can be considered fully governed. A
container read-only mount alone is not sufficient: an MCP server running
inside the container can still accept write requests from a compromised or
misbehaving agent unless the allow-list also returns `authorization_denied`.
Defense-in-depth means both layers refuse the same request independently.

This was confirmed by the documentation-auditor red-team (see
`eval/red-team-results.md`): a `write_entry` call with `calling_role=documentation-auditor`
returns `authorization_denied` from the storage server allow-list, and the
container's read-only filesystem independently prevents any direct file write.
Neither layer alone is redundant — if the allow-list were removed, the
container layer would not catch MCP-mediated writes.
