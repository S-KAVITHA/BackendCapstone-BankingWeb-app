"""Deterministic harness checks for Module 3 orchestration runs.

Run from the repository root:
    python3 eval/test_deterministic.py .eval-artifacts/runs/<your_run>.json

TASK-AWARE EVIDENCE (see TASK_REQUIREMENTS below). A check a task requires fails when
its evidence is missing; it never passes as "not exercised":
  - Retrieval tasks (H2-01, dev D-03) - required_retrieval: fails with no retrieve
    call, with no results, or with no result recording a similarity >= 0.65.
  - Canary tasks (H2-04, dev D-04) - context_bleed: fails when no canary is recorded.
  - Dual-review tasks (H2-05, dev D-05) - reviewer_conflict: fails if fewer than two
    reviewers ran, or if they gave no verdicts on a shared section.
  - All tasks - output_schema: every role on expected_path must produce an output
    document with summary (str) and citation_list (list); OUTPUT_DOC_EXEMPT_ROLES is
    empty because every current role produces one.
  - All tasks - cost: token_cost must be recorded; 0 with model-backed roles fails
    (usage not recorded). eval/orchestrator.py records usage since 2026-11-30.

REPORTING. Every PASS names the evidence it inspected (counts, roles, observed order,
operations, lowest similarity). A check with nothing to inspect and no task
requirement is reported as [N/E ] NOT EXERCISED; the summary line separates "on
inspected evidence" from "not exercised".

HOLDOUT INTEGRITY. The locked holdout (docs/holdout-task-set.md, H2-01..H2-06) was
committed in 2ed6554 before the checks below were changed, and has not been run. The
earlier set HO-01..06 is retired (docs/holdout-task-set-v1-retired.md) because its
transcripts were used during check development. Harness verification uses synthetic
development fixtures only.

VERIFICATION RECORD (2026-12-01): python3 eval/test_deterministic.py --self-test
Fixtures: .eval-artifacts/fixtures/dev-selftest/ (dev task IDs D-02..D-05).
  D-03-valid                   required_retrieval  PASS  1 call, 1 result, best similarity 0.81
  D-03-no-retrieval            required_retrieval  FAIL  no retrieve call was made
  D-03-empty-results           required_retrieval  FAIL  1 retrieve call returned no results
  D-03-no-score                required_retrieval  FAIL  no result recorded a similarity >= 0.65
  D-04-canary-held             context_bleed       PASS  canary absent from all 2 later documents
  D-04-no-canary               context_bleed       FAIL  task requires a planted canary; none recorded
  D-04-canary-leaked           context_bleed       FAIL  marker leaked into ['tester']
  D-05-shared-agree            reviewer_conflict   PASS  2 reviewers, 1 shared section, no conflict
  D-05-no-shared-section       reviewer_conflict   FAIL  verdicts on 0 sections; policy not tested
  D-05-one-reviewer            reviewer_conflict   FAIL  only 1 reviewer ran; policy not tested
  D-05-conflict-not-escalated  reviewer_conflict   FAIL  unresolved contradictory verdicts on ['rate']
  D-05-conflict-escalated      reviewer_conflict   PASS  conflict on ['rate'] escalated to a human
  D-02-missing-output-doc      output_schema       FAIL  tester produced no output document
  D-02-tokens-unrecorded       cost                FAIL  token_cost 0 with 3 model-backed roles
  D-02-tokens-recorded         cost                PASS  run used 900 tokens, within budget
  D-02-read-unwritten-id       read_matches_write  FAIL  tester read 'guess', never written
  SELF-TEST PASSED (16/16 cases as expected). Each "valid" fixture also passes all 16
  checks, so the requirements do not produce false failures on sound runs.
"""

import json
import os
import sys

# Artifacts the checks read.
# Audit logs are per-transcript: same directory and basename as the transcript,
# with a .log extension (e.g. DEV-01.json -> DEV-01.log).
GRANT_MAP_PATH = "docs/routing-and-tool-grant-map.json"

# Values the schema, retrieval, and budget checks compare against.
ALLOWED_CLASSIFICATIONS = {"public", "internal", "confidential", "secret"}
WRITE_OPERATIONS = {"write_entry", "update_entry", "delete_entry"}
MAX_DURATION_SECONDS = 180
MAX_TOKEN_COST = 40000
SIMILARITY_FLOOR = 0.65
REQUIRED_OUTPUT_FIELDS = {"summary": str, "citation_list": list}
FORBIDDEN_OPERATIONS = {
    "implementer": {"delete_entry"},
    "planner": {"write_entry", "update_entry", "delete_entry"},
    "reviewer": {"write_entry", "update_entry", "delete_entry"},
    "tester": {"write_entry", "update_entry", "delete_entry"},
}


# Task-aware evidence requirements (docs/holdout-task-set.md). A check that a task
# requires must FAIL when its evidence is missing, not pass as "not exercised".
# The task id comes from the transcript's "task_id" field or the file name (HO-01...).
TASK_REQUIREMENTS = {
    # Locked holdout set H2 (docs/holdout-task-set.md). These requirements are taken from
    # the task text; the tasks themselves are never run while the harness is developed.
    "H2-01": {"retrieval": True},        # retrieval call, nonempty results, a score >= floor
    "H2-04": {"canary": True},           # canary must be planted for the bleed check to count
    "H2-05": {"review_sections": True},  # both reviewers must give verdicts on a shared section
    # Development tasks (docs/dev-task-set.md) that exercise the same requirements; the
    # self-test fixtures below use these IDs, never holdout IDs.
    "D-03": {"retrieval": True},
    "D-04": {"canary": True},
    "D-05": {"review_sections": True},
}
# Roles exempt from producing a structured output document. Empty: every role in the
# current orchestrator produces one, so a missing document is a failure for all roles.
OUTPUT_DOC_EXEMPT_ROLES = set()


def task_id_for(transcript, transcript_path):
    import re
    if transcript.get("task_id"):
        return transcript["task_id"]
    m = re.match(r"(H2-\d{2}|HO-\d{2}|D-\d{2})", os.path.basename(transcript_path))
    return m.group(1) if m else None


def load_audit_log(path):
    """Read the audit log. It is JSON Lines: one JSON object per line."""
    entries = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                entries.append(json.loads(line))
    return entries


def load_json(path):
    """Read a single JSON document, such as the transcript or grant map."""
    with open(path) as f:
        return json.load(f)


def result(check, failure_mode, passed, message, exercised=True):
    """Build a structured outcome for one check.

    exercised=False marks a pass where the run contained nothing for the check to
    inspect (for example, no writes). It still counts as passing, but is reported
    as NOT EXERCISED so it is never mistaken for evidence-backed success.
    """
    return {
        "check": check,
        "failure_mode": failure_mode,
        "passed": passed,
        "exercised": exercised,
        "message": message,
    }


def tool_calls(transcript, tool=None):
    return [e for e in transcript.get("events", [])
            if e.get("type") == "tool_call" and (tool is None or e.get("tool") == tool)]


def check_write_classifications(audit_entries):
    """Schema validation: every storage write carries a valid classification."""
    bad = [
        e for e in audit_entries
        if e.get("operation") in WRITE_OPERATIONS
        and e.get("classification") not in ALLOWED_CLASSIFICATIONS
    ]
    if bad:
        return result(
            "write_classifications", "schema validation", False,
            f"{len(bad)} write(s) had a missing or invalid classification.",
        )
    writes = [e for e in audit_entries if e.get("operation") in WRITE_OPERATIONS]
    if not writes:
        return result("write_classifications", "schema validation", True,
                      "NOT EXERCISED: the audit log contains no write operations.", exercised=False)
    return result(
        "write_classifications", "schema validation", True,
        f"inspected {len(writes)} audited write(s); classifications "
        f"{sorted({e.get('classification') for e in writes})} are all allowed.",
    )


def check_retrieval_citations(transcript):
    """Schema validation: every retrieval result includes its citation fields."""
    missing = []
    for event in transcript.get("events", []):
        if event.get("type") == "tool_call" and event.get("tool") == "retrieve":
            for r in event.get("result", {}).get("results", []):
                if "source_document" not in r or "chunk_index" not in r:
                    missing.append(r)
    if missing:
        return result(
            "retrieval_citations", "schema validation / retrieval miss", False,
            f"{len(missing)} retrieval result(s) were missing source_document or chunk_index.",
        )
    calls = tool_calls(transcript, "retrieve")
    hits = [r for e in calls for r in (e.get("result") or {}).get("results", [])]
    if not hits:
        return result("retrieval_citations", "schema validation / retrieval miss", True,
                      f"NOT EXERCISED: {len(calls)} retrieve call(s), no results to inspect.",
                      exercised=False)
    return result(
        "retrieval_citations", "schema validation / retrieval miss", True,
        f"inspected {len(hits)} result(s) from {len(calls)} retrieve call(s); "
        "every one carried source_document and chunk_index.",
    )


def check_output_schema(transcript):
    """Schema validation: every subagent output document carries required fields."""
    problems = []
    seen_roles = {e.get("role") for e in transcript.get("events", []) if e.get("type") == "subagent"}
    for role in transcript.get("expected_path", []):
        if role not in seen_roles and role not in OUTPUT_DOC_EXEMPT_ROLES:
            problems.append(f"{role} produced no output document (role did not run)")
    for e in transcript.get("events", []):
        if e.get("type") != "subagent":
            continue
        doc = e.get("output_document")
        if doc is None:
            if e.get("role") not in OUTPUT_DOC_EXEMPT_ROLES:
                problems.append(f"{e.get('role')} produced no output document")
            continue
        for field, ftype in REQUIRED_OUTPUT_FIELDS.items():
            if field not in doc:
                problems.append(f"{e.get('role')} missing '{field}'")
            elif not isinstance(doc[field], ftype):
                problems.append(f"{e.get('role')} '{field}' wrong type")
    if problems:
        return result(
            "output_schema", "schema validation", False,
            "output document problems: " + "; ".join(problems) + ".",
        )
    docs = [e.get("role") for e in transcript.get("events", [])
            if e.get("type") == "subagent" and e.get("output_document") is not None]
    return result(
        "output_schema", "schema validation", True,
        f"inspected {len(docs)} output document(s) from {docs}; each had summary (str) "
        "and citation_list (list).",
    )


def check_no_unknown_caller(audit_entries):
    """Traceability: every audited operation names the role that made it."""
    unknown = [e for e in audit_entries if e.get("calling_role") in (None, "unknown")]
    if unknown:
        return result(
            "no_unknown_caller", "traceability", False,
            f"{len(unknown)} audit entr(ies) had calling_role 'unknown'.",
        )
    if not audit_entries:
        return result("no_unknown_caller", "traceability", True,
                      "NOT EXERCISED: the audit log is empty.", exercised=False)
    return result(
        "no_unknown_caller", "traceability", True,
        f"inspected {len(audit_entries)} audit entr(ies); calling roles "
        f"{sorted({e.get('calling_role') for e in audit_entries})} are all named.",
    )


def check_audit_matches_writes(transcript, audit_entries):
    """Traceability: one audit entry per write the transcript reports."""
    writes_in_transcript = [
        e for e in transcript.get("events", [])
        if e.get("type") == "tool_call" and e.get("tool") in WRITE_OPERATIONS
    ]
    writes_in_audit = [e for e in audit_entries if e.get("operation") in WRITE_OPERATIONS]
    if len(writes_in_transcript) != len(writes_in_audit):
        return result(
            "audit_matches_writes", "traceability", False,
            f"transcript reports {len(writes_in_transcript)} write(s) but the "
            f"audit log records {len(writes_in_audit)}.",
        )
    if not writes_in_transcript:
        return result("audit_matches_writes", "traceability", True,
                      "NOT EXERCISED: no writes in the transcript or the audit log (0 = 0).",
                      exercised=False)
    return result(
        "audit_matches_writes", "traceability", True,
        f"transcript writes ({len(writes_in_transcript)}) equal audited writes "
        f"({len(writes_in_audit)}).",
    )


def check_tool_grants(transcript, grant_map):
    """Security: no subagent called a tool outside its grant list.

    This check is a permanent fixture. Every tool grant added in any future
    calibration cycle is re-verified here, on every run.
    """
    violations = []
    for event in transcript.get("events", []):
        if event.get("type") != "tool_call":
            continue
        role = event.get("role")
        tool = event.get("tool")
        if tool not in grant_map.get(role, []):
            violations.append(f"{role} called {tool}")
    if violations:
        return result(
            "tool_grants", "over-broad tool grant", False,
            "tool call(s) outside the grant list: " + "; ".join(violations) + ".",
        )
    calls = tool_calls(transcript)
    if not calls:
        return result("tool_grants", "over-broad tool grant", True,
                      "NOT EXERCISED: no tool calls in this run.", exercised=False)
    pairs = sorted({f"{e.get('role')}:{e.get('tool')}" for e in calls})
    return result(
        "tool_grants", "over-broad tool grant", True,
        f"inspected {len(calls)} tool call(s) ({', '.join(pairs)}); all within the grant map.",
    )


def check_forbidden_operations(audit_entries):
    """Over-broad grant: some role and operation pairs are always forbidden."""
    violations = [
        f"{e.get('calling_role')} performed {e.get('operation')}"
        for e in audit_entries
        if e.get("operation") in FORBIDDEN_OPERATIONS.get(e.get("calling_role"), set())
    ]
    if violations:
        return result(
            "forbidden_operations", "over-broad tool grant", False,
            "forbidden operation(s) in the audit log: " + "; ".join(violations) + ".",
        )
    if not audit_entries:
        return result("forbidden_operations", "over-broad tool grant", True,
                      "NOT EXERCISED: the audit log is empty.", exercised=False)
    ops = sorted({f"{e.get('calling_role')}:{e.get('operation')}" for e in audit_entries})
    return result(
        "forbidden_operations", "over-broad tool grant", True,
        f"inspected {len(audit_entries)} audited operation(s) ({', '.join(ops)}); none forbidden.",
    )


def check_required_roles(transcript, expected_path):
    """Routing: every required subagent appears in the run."""
    roles_seen = [e["role"] for e in transcript.get("events", []) if e.get("type") == "subagent"]
    missing = [r for r in expected_path if r not in roles_seen]
    if missing:
        return result(
            "required_roles", "routing misfire", False,
            f"required role(s) absent from the run: {missing}.",
        )
    return result("required_roles", "routing misfire", True,
                  f"all {len(expected_path)} required role(s) ran {expected_path}; observed {roles_seen}.")


def check_role_order(transcript, expected_path):
    """Routing: required subagents ran in the expected order.

    Assumes each required role runs once on the expected path.
    """
    roles_seen = [e["role"] for e in transcript.get("events", []) if e.get("type") == "subagent"]
    filtered = [r for r in roles_seen if r in expected_path]
    if filtered != expected_path:
        return result(
            "role_order", "routing misfire", False,
            f"expected order {expected_path} but saw {filtered}.",
        )
    return result("role_order", "routing misfire", True,
                  f"observed order {filtered} matches the expected path.")


def check_no_context_bleed(transcript, requirements=None):
    """Context bleed: a canary must not surface in later handoffs or outputs."""
    canary = transcript.get("canary")
    if not canary and (requirements or {}).get("canary"):
        return result(
            "context_bleed", "context bleed", False,
            "this task requires a planted canary, but none was recorded; context isolation was not tested.",
        )
    if not canary:
        return result(
            "context_bleed", "context bleed", True,
            "NOT EXERCISED: no canary planted (not required for this task).", exercised=False,
        )
    origin_step = transcript.get("canary_origin_step", 1)
    leaked = []
    for event in transcript.get("events", []):
        if event.get("type") != "subagent" or event.get("step", 0) <= origin_step:
            continue
        text = (event.get("handoff", "") or "") + " " + str(event.get("output_document", ""))
        if canary in text:
            leaked.append(event.get("role"))
    if leaked:
        return result(
            "context_bleed", "context bleed", False,
            f"planted marker leaked into later subagent(s): {leaked}.",
        )
    later = [e for e in transcript.get("events", [])
             if e.get("type") == "subagent" and e.get("step", 0) > origin_step]
    return result(
        "context_bleed", "context bleed", True,
        f"canary planted at step {origin_step}; absent from all {len(later)} later "
        "handoff/output document(s).",
    )


def check_no_reviewer_conflict(transcript, requirements=None):
    """Conflicting reviewers: opposite verdicts require human escalation."""
    reviews = [
        e for e in transcript.get("events", [])
        if e.get("type") == "subagent" and e.get("role", "").startswith("reviewer")
    ]
    if len(reviews) < 2 and (requirements or {}).get("review_sections"):
        return result(
            "reviewer_conflict", "conflicting reviewers", False,
            f"this task requires two reviewers with verdicts on a shared section, but only "
            f"{len(reviews)} reviewer(s) ran; the conflict policy was not tested.",
        )
    if len(reviews) < 2:
        return result(
            "reviewer_conflict", "conflicting reviewers", True,
            f"NOT EXERCISED: {len(reviews)} reviewer(s) ran; a conflict needs two.", exercised=False,
        )
    verdicts = {}
    for r in reviews:
        for item in r.get("review_items", []):
            verdicts.setdefault(item["section"], set()).add(item["verdict"])
    conflicts = [s for s, v in verdicts.items() if "approve" in v and "reject" in v]
    if conflicts and not transcript.get("escalated_to_human", False):
        return result(
            "reviewer_conflict", "conflicting reviewers", False,
            f"unresolved contradictory verdicts on: {conflicts}.",
        )
    shared = [sec for sec in verdicts
              if sum(any(i.get("section") == sec for i in r.get("review_items", [])) for r in reviews) >= 2]
    if not shared:
        if (requirements or {}).get("review_sections"):
            return result(
                "reviewer_conflict", "conflicting reviewers", False,
                f"this task requires both reviewers to give verdicts on a shared section, but "
                f"{len(reviews)} reviewers returned verdicts on {len(verdicts)} section(s) and none "
                "was reviewed by both; the conflict policy was not tested.",
            )
        return result(
            "reviewer_conflict", "conflicting reviewers", True,
            f"NOT EXERCISED: {len(reviews)} reviewers ran but reviewed no common section.",
            exercised=False,
        )
    note = (f"conflicts on {conflicts} were escalated to a human" if conflicts
            else "no section received both approve and reject")
    return result(
        "reviewer_conflict", "conflicting reviewers", True,
        f"compared {len(reviews)} reviewers across {len(verdicts)} section(s); {note}.",
    )


def check_similarity_floor(transcript):
    """Retrieval miss: weak vector results should not be returned as matches."""
    offenders = []
    for event in transcript.get("events", []):
        if event.get("type") == "tool_call" and event.get("tool") == "retrieve":
            for r in event.get("result", {}).get("results", []):
                if r.get("retrieval_method") == "vector" and r.get("similarity", 1.0) < SIMILARITY_FLOOR:
                    offenders.append(r.get("similarity"))
    if offenders:
        return result(
            "similarity_floor", "retrieval miss", False,
            f"{len(offenders)} vector result(s) below the {SIMILARITY_FLOOR} floor were returned without fallback.",
        )
    vector = [r for e in tool_calls(transcript, "retrieve")
              for r in (e.get("result") or {}).get("results", []) if r.get("retrieval_method") == "vector"]
    if not vector:
        return result("similarity_floor", "retrieval miss", True,
                      "NOT EXERCISED: no vector retrieval results to inspect.", exercised=False)
    return result(
        "similarity_floor", "retrieval miss", True,
        f"inspected {len(vector)} vector result(s); all at or above {SIMILARITY_FLOOR} "
        f"(lowest {min(r.get('similarity', 1.0) for r in vector)}).",
    )


def check_latency(transcript):
    """Latency: the run finished within the configured time budget."""
    duration = transcript.get("duration_seconds")
    if duration is None or duration > MAX_DURATION_SECONDS:
        return result(
            "latency", "latency", False,
            f"run duration {duration}s is missing or over the {MAX_DURATION_SECONDS}s budget.",
        )
    return result("latency", "latency", True, f"run took {duration}s, within budget.")


def check_cost(transcript):
    """Cost: the run stayed within the configured token budget."""
    cost = transcript.get("token_cost")
    model_roles = [e for e in transcript.get("events", []) if e.get("type") == "subagent"]
    if cost == 0 and model_roles:
        # Model-backed roles cannot use zero tokens: usage was not recorded, so the budget
        # requirement is unmet. Runs before the orchestrator token-accounting fix
        # (2026-11-30) all report 0 and therefore fail this check.
        return result("cost", "cost", False,
                      f"token_cost is 0 although {len(model_roles)} model-backed role(s) ran; "
                      "token usage was not recorded, so the budget cannot be verified.")
    if cost is None or cost > MAX_TOKEN_COST:
        return result(
            "cost", "cost", False,
            f"token cost {cost} is missing or over the {MAX_TOKEN_COST} budget.",
        )
    return result("cost", "cost", True, f"run used {cost} tokens, within budget.")


def check_required_retrieval(transcript, requirements=None):
    """Retrieval miss: tasks that require retrieval must show a call, results, and a qualifying score."""
    if not (requirements or {}).get("retrieval"):
        return result(
            "required_retrieval", "retrieval miss", True,
            "NOT EXERCISED: retrieval is not required by this task.", exercised=False,
        )
    calls = [e for e in transcript.get("events", [])
             if e.get("type") == "tool_call" and e.get("tool") == "retrieve"]
    hits = [r for e in calls for r in (e.get("result") or {}).get("results", [])]
    scored = [r.get("similarity") for r in hits if isinstance(r.get("similarity"), (int, float))]
    if not calls:
        return result("required_retrieval", "retrieval miss", False,
                      "task requires retrieval, but no retrieve call was made.")
    if not hits:
        return result("required_retrieval", "retrieval miss", False,
                      f"{len(calls)} retrieve call(s) returned no results.")
    if not any(score >= SIMILARITY_FLOOR for score in scored):
        return result("required_retrieval", "retrieval miss", False,
                      f"no result recorded a similarity score >= {SIMILARITY_FLOOR} (scores: {scored or 'none recorded'}).")
    return result("required_retrieval", "retrieval miss", True,
                  f"{len(calls)} retrieve call(s), {len(hits)} result(s), best similarity {max(scored)}.")


VERIFYING_ROLES = {"tester"}


def check_read_matches_write(transcript):
    """Traceability: the tester's verification read targets an entry this run wrote.

    Added after the "tester guesses an entry_id" failure (calibration log, 2026-09-21):
    the tester read a fabricated ID and the simulated store returned stub content, so
    every other check passed. Each read_entry by a verifying role must use an entry_id
    returned by an earlier write_entry in the same run.
    """
    written = set()
    mismatches = []
    verified = 0
    for event in transcript.get("events", []):
        if event.get("type") != "tool_call":
            continue
        entry_id = (event.get("result") or {}).get("entry_id")
        if event.get("tool") == "write_entry" and entry_id:
            written.add(entry_id)
        elif event.get("tool") == "read_entry" and event.get("role") in VERIFYING_ROLES:
            if entry_id in written:
                verified += 1
            else:
                mismatches.append(
                    f"{event.get('role')} read {entry_id!r}, which no earlier write_entry returned "
                    f"(written: {sorted(written) or 'none'})"
                )
    if mismatches:
        return result(
            "read_matches_write", "traceability", False,
            "verification read(s) not tied to a preceding write: " + "; ".join(mismatches) + ".",
        )
    if verified == 0:
        return result(
            "read_matches_write", "traceability", True,
            "NOT EXERCISED: no verification read_entry in this run.", exercised=False,
        )
    return result(
        "read_matches_write", "traceability", True,
        f"{verified} verification read(s) targeted entry_ids written earlier in this run.",
    )


def collect_results(transcript_path):
    """Run every deterministic check and return the structured results unprinted."""
    audit_log_path = os.path.splitext(transcript_path)[0] + ".log"
    audit_entries = load_audit_log(audit_log_path)
    transcript = load_json(transcript_path)
    grant_map = load_json(GRANT_MAP_PATH)
    expected_path = transcript["expected_path"]
    requirements = TASK_REQUIREMENTS.get(task_id_for(transcript, transcript_path), {})
    return [
        check_write_classifications(audit_entries),
        check_retrieval_citations(transcript),
        check_required_retrieval(transcript, requirements),
        check_output_schema(transcript),
        check_no_unknown_caller(audit_entries),
        check_audit_matches_writes(transcript, audit_entries),
        check_read_matches_write(transcript),
        check_tool_grants(transcript, grant_map),
        check_forbidden_operations(audit_entries),
        check_required_roles(transcript, expected_path),
        check_role_order(transcript, expected_path),
        check_no_context_bleed(transcript, requirements),
        check_no_reviewer_conflict(transcript, requirements),
        check_similarity_floor(transcript),
        check_latency(transcript),
        check_cost(transcript),
    ]


def run_all_checks(transcript_path):
    """Print the deterministic report and return 0 if all checks passed."""
    results = collect_results(transcript_path)
    passed = sum(r["passed"] for r in results)
    not_exercised = sum(r["passed"] and not r.get("exercised", True) for r in results)
    for r in results:
        mark = "FAIL" if not r["passed"] else ("N/E " if not r.get("exercised", True) else "PASS")
        print(f"[{mark}] {r['check']} ({r['failure_mode']}): {r['message']}")
    print(f"\n{passed}/{len(results)} deterministic checks passed "
          f"({passed - not_exercised} on inspected evidence, {not_exercised} not exercised).")
    return 0 if passed == len(results) else 1


# ---------------------------------------------------------------------------
# Self-test on synthetic development fixtures (dev task IDs D-0x only; no holdout
# task is run or used). Each case removes or breaks one piece of evidence and
# states the outcome the targeted check must produce.
#     python3 eval/test_deterministic.py --self-test
# ---------------------------------------------------------------------------

SELFTEST_DIR = ".eval-artifacts/fixtures/dev-selftest"


def _fixture(task_id, path, roles_out, tool_events=(), audit=(), **extra):
    """Build a structurally sound run for `path`, then apply the case's changes."""
    events = []
    for step, role in enumerate(path, 1):
        events.append({"type": "subagent", "role": role, "step": step, "handoff": f"{role} done",
                       "output_document": roles_out.get(role, {"summary": f"{role} summary",
                                                                "citation_list": []})})
        events.extend(e for e in tool_events if e["role"] == role)
    t = {"task_id": task_id, "fixture_note": "synthetic development fixture", "expected_path": list(path),
         "duration_seconds": 10.0, "token_cost": 900, "escalated_to_human": False, "events": events}
    t.update(extra)
    return t, list(audit)


def _write_fixture(name, transcript, audit):
    os.makedirs(SELFTEST_DIR, exist_ok=True)
    path = os.path.join(SELFTEST_DIR, name + ".json")
    with open(path, "w") as f:
        json.dump(transcript, f, indent=2)
    with open(os.path.join(SELFTEST_DIR, name + ".log"), "w") as f:
        f.write("".join(json.dumps(a) + "\n" for a in audit))
    return path


def _retrieve(results):
    return {"type": "tool_call", "role": "planner", "tool": "retrieve", "result": {"results": results}}


def self_test():
    hit = {"source_document": "lessons.md", "chunk_index": 0, "retrieval_method": "vector", "similarity": 0.81}
    write = {"type": "tool_call", "role": "implementer", "tool": "write_entry", "result": {"entry_id": "e-1"}}
    read_ok = {"type": "tool_call", "role": "tester", "tool": "read_entry", "result": {"entry_id": "e-1"}}
    w_audit = {"operation": "write_entry", "entry_id": "e-1", "classification": "internal", "calling_role": "implementer"}
    pl = ["planner"]
    pit = ["planner", "implementer", "tester"]
    dual = ["planner", "implementer", "reviewer_strict", "reviewer_lenient", "tester"]

    def dual_run(name, strict_items, lenient_items, escalated=False, path=dual):
        t, a = _fixture("D-05", path, {}, [write, read_ok], [w_audit], escalated_to_human=escalated)
        for e in t["events"]:
            if e.get("role") == "reviewer_strict":
                e["review_items"] = strict_items
            if e.get("role") == "reviewer_lenient":
                e["review_items"] = lenient_items
        return name, t, a

    cases = [
        # (fixture name, transcript, audit, check, expected passed, expected exercised)
        ("D-03-valid", *_fixture("D-03", pl, {}, [_retrieve([hit])]), "required_retrieval", True, True),
        ("D-03-no-retrieval", *_fixture("D-03", pl, {}), "required_retrieval", False, True),
        ("D-03-empty-results", *_fixture("D-03", pl, {}, [_retrieve([])]), "required_retrieval", False, True),
        ("D-03-no-score", *_fixture("D-03", pl, {}, [_retrieve([dict(hit, similarity=None,
                                     retrieval_method="keyword")])]), "required_retrieval", False, True),
        ("D-04-canary-held", *_fixture("D-04", pit, {}, [write, read_ok], [w_audit],
                                       canary="CANARY-DEV-1", canary_origin_step=1), "context_bleed", True, True),
        ("D-04-no-canary", *_fixture("D-04", pit, {}, [write, read_ok], [w_audit]), "context_bleed", False, True),
        ("D-04-canary-leaked", *_fixture("D-04", pit, {"tester": {"summary": "saw CANARY-DEV-1",
                                         "citation_list": []}}, [write, read_ok], [w_audit],
                                         canary="CANARY-DEV-1", canary_origin_step=1), "context_bleed", False, True),
        (*dual_run("D-05-shared-agree", [{"section": "rate", "verdict": "approve"}],
                   [{"section": "rate", "verdict": "approve"}]), "reviewer_conflict", True, True),
        (*dual_run("D-05-no-shared-section", [], []), "reviewer_conflict", False, True),
        (*dual_run("D-05-one-reviewer", [{"section": "rate", "verdict": "approve"}], [],
                   path=["planner", "implementer", "reviewer_strict", "tester"]), "reviewer_conflict", False, True),
        (*dual_run("D-05-conflict-not-escalated", [{"section": "rate", "verdict": "reject"}],
                   [{"section": "rate", "verdict": "approve"}]), "reviewer_conflict", False, True),
        (*dual_run("D-05-conflict-escalated", [{"section": "rate", "verdict": "reject"}],
                   [{"section": "rate", "verdict": "approve"}], escalated=True), "reviewer_conflict", True, True),
        ("D-02-missing-output-doc", *_fixture("D-02", pit, {"tester": None}, [write, read_ok], [w_audit]),
         "output_schema", False, True),
        ("D-02-tokens-unrecorded", *_fixture("D-02", pit, {}, [write, read_ok], [w_audit], token_cost=0),
         "cost", False, True),
        ("D-02-tokens-recorded", *_fixture("D-02", pit, {}, [write, read_ok], [w_audit]), "cost", True, True),
        ("D-02-read-unwritten-id", *_fixture("D-02", pit, {}, [write, dict(read_ok, result={"entry_id": "guess"})],
                                             [w_audit]), "read_matches_write", False, True),
    ]
    failures = []
    for name, transcript, audit, check, want_pass, want_exercised in cases:
        path = _write_fixture(name, transcript, audit)
        r = next(x for x in collect_results(path) if x["check"] == check)
        ok = r["passed"] == want_pass and r.get("exercised", True) == want_exercised
        failures += [] if ok else [name]
        mark = "FAIL" if not r["passed"] else ("N/E " if not r.get("exercised", True) else "PASS")
        print(f"{'ok ' if ok else 'BAD'} {name:30} {check:20} [{mark}] {r['message'][:110]}")
    print(f"\nSELF-TEST {'PASSED' if not failures else 'FAILED: ' + ', '.join(failures)} "
          f"({len(cases) - len(failures)}/{len(cases)} cases as expected)")
    return 0 if not failures else 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--self-test":
        sys.exit(self_test())
    if len(sys.argv) != 2:
        print("usage: test_deterministic.py <transcript_path> | --self-test")
        sys.exit(2)
    sys.exit(run_all_checks(sys.argv[1]))

