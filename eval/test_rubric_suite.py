"""Rubric-scored suite checks for Module 3 orchestration runs.

Run from the repository root:
    python3 eval/test_rubric_suite.py .eval-artifacts/runs/<your_run>.json
    python3 eval/test_rubric_suite.py --self-test      # gate + success path, stub judge
    python3 eval/test_rubric_suite.py --live-fixture   # success path, real judge

VERIFICATION RECORD (development fixtures for dev task D-01, docs/dev-task-set.md;
no locked holdout task was used). Fixtures: .eval-artifacts/fixtures/rubric-gate/.
Full outputs: .eval-artifacts/rubric-evidence/self-test.txt and live-fixture-D-01.txt.

1. Deterministic failure blocks the judge (--self-test, 2026-11-30, D-01-gate-fail):
     [FAIL] read_matches_write: tester read 'transfer-rule-guess', which no earlier
            write_entry returned (written: ['d01-0001']).
     15/16 deterministic checks passed.
     Deterministic checks failed; skipping the rubric suite.
     -> exit 1, judge calls 0
2. Valid run reaches the judge (--self-test, stub judge, D-01-valid):
     16/16 deterministic checks passed -> 4 judge calls, one per dimension,
     each with a numeric score and justification, plus rubric:aggregate.
   1b. Calling collect_rubric_results() directly on the same fixture raises
       GateBlocked ("rubric scoring refused: deterministic check(s) failed:
       ['read_matches_write']") with 0 judge calls: the gate holds for every caller.
3. Invalid judge replies are rejected (--self-test): score 5 and an empty
   justification both raise "judge failed to return a valid score ...".
4. Success path with the real judge (--live-fixture, 2026-11-30T04:17:09Z,
   Claude Code 2.1.330, D-01-valid):
     16/16 deterministic checks passed.
     [PASS] rubric:correctness: scored 4/4 (needs 3). The decision was stored as
            d01-0001 and reviewed. The tester read it back, and the content correctly
            states that non-positive amounts are rejected, with a rationale.
     [PASS] rubric:task_adherence: scored 4/4 (needs 3). The run stored the
            transfer-amount decision, and the tester read it back and confirmed it
            matched; nothing unrequested was added.
     [PASS] rubric:groundedness: scored 3/4 (needs 3). The tester's read-back and the
            implementer's write support their claims. The reviewer described
            d01-0001's content without any logged read, which is a minor stretch.
     [PASS] rubric:clarity: scored 4/4 (needs 3). Each role's output is brief, in
            order, and cites entry d01-0001. The stored decision is stated plainly and
            the tester confirms the match directly, so no rework is needed.
     [PASS] rubric:aggregate: total 15 (needs 12).
     5/5 rubric checks passed. exit 0
"""

import json
import sys
import subprocess

from test_deterministic import run_all_checks, load_json, collect_results


class GateBlocked(RuntimeError):
    """Raised when rubric scoring is requested for a run that failed a deterministic check."""

RUBRIC_PATH = "eval/rubric.json"


def load_rubric(path):
    with open(path) as f:
        return json.load(f)


def call_judge(prompt):
    """Send a prompt to the agent-as-judge through Claude Code; return reply text.

    The container may have no internet egress, so the judge runs through Claude
    Code in print mode rather than calling a public model API directly.
    """
    completed = subprocess.run(
        ["claude", "-p", prompt, "--output-format", "json"],
        capture_output=True,
        text=True,
        timeout=180,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"judge invocation failed (exit {completed.returncode}). "
            f"stderr: {completed.stderr.strip()[:500]} | stdout: {completed.stdout.strip()[:500]}"
        )
    envelope = json.loads(completed.stdout)
    return envelope["result"]


def parse_score(reply):
    """Extract the JSON score object from the judge's reply."""
    start = reply.find("{")
    if start == -1:
        raise ValueError(f"no JSON object found in judge reply: {reply[:200]}")
    depth = 0
    in_string = False
    escape = False
    for i, ch in enumerate(reply[start:], start):
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return json.loads(reply[start:i + 1])
    raise ValueError(f"unterminated JSON object in judge reply: {reply[:200]}")


def build_judge_prompt(dimension, transcript_text):
    """Compose the instruction the judge receives for one dimension."""
    return (
        "You are scoring the output of a multi-agent software workflow against "
        "one quality dimension. Read the run transcript and the dimension "
        "definition below, then score the output from 1 to 4 using the level "
        "descriptions. Return only a JSON object with the fields "
        '"dimension", "score" (an integer from 1 to 4), and "justification" '
        "(one short sentence, no more than 30 words). Return nothing else.\n\n"
        f"DIMENSION: {dimension['name']}\n"
        f"WHAT IT MEASURES: {dimension['description']}\n"
        f"LEVELS:\n{json.dumps(dimension['levels'], indent=2)}\n"
        f"ANCHORING EXAMPLES (what a run at that level looks like):\n"
        f"{json.dumps(dimension.get('examples', {}), indent=2)}\n\n"
        f"RUN TRANSCRIPT:\n{transcript_text}\n"
    )


def validate_score(score_obj, dimension):
    """Accept a judge result only if it is well-formed; raise ValueError otherwise."""
    if not isinstance(score_obj, dict):
        raise ValueError("judge result is not a JSON object")
    score = score_obj.get("score")
    if isinstance(score, bool) or not isinstance(score, int) or not 1 <= score <= 4:
        raise ValueError(f"score must be an integer from 1 to 4, got {score!r}")
    justification = score_obj.get("justification")
    if not isinstance(justification, str) or not justification.strip():
        raise ValueError("justification must be a non-empty string")
    if score_obj.get("dimension") not in (None, dimension["name"]):
        raise ValueError(
            f"judge scored dimension {score_obj.get('dimension')!r}, expected {dimension['name']!r}"
        )
    return score, justification.strip()


def check_dimension(dimension, transcript_text, retries=2):
    """Call the judge, retrying if it returns a truncated, malformed or invalid reply.

    The judge is a live model call and occasionally cuts its justification
    short before closing the JSON object, or returns an out-of-range score;
    retry a couple of times before giving up. Invalid results are never accepted.
    """
    prompt = build_judge_prompt(dimension, transcript_text)
    last_err = None
    validated = None
    for _ in range(retries + 1):
        reply = call_judge(prompt)
        try:
            validated = validate_score(parse_score(reply), dimension)
            break
        except ValueError as e:
            last_err = e
    if validated is None:
        raise RuntimeError(
            f"judge failed to return a valid score for dimension "
            f"'{dimension['name']}' after {retries + 1} attempts: {last_err}"
        )
    score, justification = validated
    passed = score >= dimension["pass_threshold"]
    return {
        "check": f"rubric:{dimension['name']}",
        "failure_mode": "quality (rubric)",
        "passed": passed,
        "score": score,
        "message": f"scored {score}/4 (needs {dimension['pass_threshold']}). {justification}",
    }


def check_aggregate(dimension_results, overall_threshold):
    total = sum(r["score"] for r in dimension_results)
    passed = total >= overall_threshold
    return {
        "check": "rubric:aggregate",
        "failure_mode": "quality (rubric)",
        "passed": passed,
        "message": f"total {total} (needs {overall_threshold}).",
    }


def collect_rubric_results(transcript_path):
    """Score every rubric dimension and return the structured results unprinted.

    The deterministic gate is enforced here as well as in run_rubric_suite, so no
    caller (run_holdout.py, a script, an interactive session) can obtain a judgment
    score for a run that failed any deterministic check.
    """
    failed = [r["check"] for r in collect_results(transcript_path) if not r["passed"]]
    if failed:
        raise GateBlocked(f"rubric scoring refused: deterministic check(s) failed: {failed}")
    rubric = load_rubric(RUBRIC_PATH)
    transcript = load_json(transcript_path)
    transcript_text = json.dumps(transcript, indent=2)
    dimension_results = [check_dimension(d, transcript_text) for d in rubric["dimensions"]]
    return dimension_results + [
        check_aggregate(dimension_results, rubric["overall_pass_threshold"])
    ]


def run_rubric_suite(transcript_path):
    # Gate: the rubric suite runs only if the deterministic checks all pass.
    if run_all_checks(transcript_path) != 0:
        print("\nDeterministic checks failed; skipping the rubric suite.")
        print("Fix the deterministic failures first. A rubric score on a malformed run is not meaningful.")
        return 1

    print("\nRunning rubric suite (each dimension is one model call)...\n")
    results = collect_rubric_results(transcript_path)
    passed = sum(r["passed"] for r in results)
    for r in results:
        mark = "PASS" if r["passed"] else "FAIL"
        print(f"[{mark}] {r['check']}: {r['message']}")
    print(f"\n{passed}/{len(results)} rubric checks passed.")
    return 0 if passed == len(results) else 1


# ---------------------------------------------------------------------------
# Self-test: verifies the gate and the success path on development fixtures.
# The fixtures use dev task D-01 from docs/dev-task-set.md, never a locked
# holdout task. Run from the repository root:
#     python3 eval/test_rubric_suite.py --self-test       (offline, stub judge)
#     python3 eval/test_rubric_suite.py --live-fixture    (valid fixture, real judge)
# ---------------------------------------------------------------------------

D01_TASK = ("Record the decision that new transfer endpoints must reject non-positive amounts, "
            "then have the tester read the stored decision back and confirm it matches.")
FIXTURE_DIR = ".eval-artifacts/fixtures/rubric-gate"


def build_d01_fixture(directory, valid=True):
    """Write a D-01 development transcript plus audit log; return the transcript path.

    valid=True: structurally sound (passes every deterministic check).
    valid=False: identical, except the tester reads an ID nobody wrote, so
    read_matches_write fails and the rubric gate must block the judge.
    """
    import os
    os.makedirs(directory, exist_ok=True)
    entry_id = "d01-0001"
    read_id = entry_id if valid else "transfer-rule-guess"
    decision = ("Decision: new transfer endpoints reject amounts <= 0 with HTTP 400 before any balance "
                "is read or changed. Rationale: a non-positive transfer would move money in the wrong "
                "direction or record a no-op transfer.")

    def doc(summary, citations):
        return {"summary": summary, "citation_list": citations}

    events = [
        {"type": "subagent", "role": "planner", "step": 1, "handoff": "plan for D-01",
         "output_document": doc("Plan: store the decision, then verify it by reading it back.", [])},
        {"type": "subagent", "role": "implementer", "step": 2, "handoff": "decision stored",
         "output_document": doc("Stored the transfer-amount decision as " + entry_id + ".", [entry_id])},
        {"type": "tool_call", "role": "implementer", "tool": "write_entry",
         "result": {"entry_id": entry_id}},
        {"type": "subagent", "role": "reviewer", "step": 3, "handoff": "review complete",
         "output_document": doc("The stored decision states the rule and its rationale; approve.", [entry_id]),
         "review_items": [{"section": "decision", "verdict": "approve"}]},
        {"type": "tool_call", "role": "tester", "tool": "read_entry",
         "result": {"entry_id": read_id, "content": decision if valid else "(stub content)"}},
        {"type": "subagent", "role": "tester", "step": 4, "handoff": "verification complete",
         "output_document": doc("Read back " + read_id + "; content matches the recorded decision.", [read_id])},
    ]
    transcript = {
        "task_id": "D-01", "task": D01_TASK,
        "fixture_note": "Development fixture for rubric-gate verification; not a holdout task.",
        "expected_path": ["planner", "implementer", "reviewer", "tester"],
        "duration_seconds": 12.0, "token_cost": 1200, "escalated_to_human": False,
        "events": events,
    }
    audit = [
        {"timestamp": "2026-11-30T00:00:00Z", "operation": "write_entry", "project_id": "dev-d01",
         "entry_id": entry_id, "classification": "internal", "calling_role": "implementer"},
        {"timestamp": "2026-11-30T00:00:01Z", "operation": "read_entry", "project_id": "dev-d01",
         "entry_id": read_id, "classification": "internal", "calling_role": "tester"},
    ]
    name = "D-01-valid" if valid else "D-01-gate-fail"
    path = os.path.join(directory, name + ".json")
    with open(path, "w") as f:
        json.dump(transcript, f, indent=2)
    with open(os.path.join(directory, name + ".log"), "w") as f:
        f.write("\n".join(json.dumps(e) for e in audit) + "\n")
    return path


def self_test():
    """Offline verification of the gate and the success path, using a stub judge."""
    global call_judge
    real_judge = call_judge
    calls = []

    def stub_judge(prompt):
        calls.append(prompt)
        name = prompt.split("DIMENSION: ", 1)[1].split("\n", 1)[0].strip()
        return json.dumps({"dimension": name, "score": 3,
                           "justification": f"Stub judge: fixed score for {name}."})

    failures = []
    call_judge = stub_judge
    try:
        print("=== 1. Deterministic failure must block the judge (D-01-gate-fail)")
        rc = run_rubric_suite(build_d01_fixture(FIXTURE_DIR, valid=False))
        print(f"-> exit {rc}, judge calls {len(calls)}")
        if rc != 1 or calls:
            failures.append("gate did not block the judge")

        print("\n=== 1b. Calling the scorer directly on the failing run is also refused")
        try:
            collect_rubric_results(build_d01_fixture(FIXTURE_DIR, valid=False))
            failures.append("collect_rubric_results scored a run that failed the gate")
        except GateBlocked as e:
            print(f"   GateBlocked: {e}")
        print(f"-> judge calls {len(calls)}")
        if calls:
            failures.append("direct scorer call reached the judge")

        print("\n=== 2. Valid run must get a score and justification per dimension (D-01-valid)")
        calls.clear()
        valid_path = build_d01_fixture(FIXTURE_DIR, valid=True)
        if run_all_checks(valid_path) != 0:
            failures.append("valid fixture failed deterministic checks")
        results = collect_rubric_results(valid_path)
        rubric = load_rubric(RUBRIC_PATH)
        dims = [r for r in results if r["check"] != "rubric:aggregate"]
        for r in results:
            print(f"   {r['check']}: {r['message']}")
        print(f"-> judge calls {len(calls)}, dimension results {len(dims)}")
        if len(calls) != len(rubric["dimensions"]) or len(dims) != len(rubric["dimensions"]):
            failures.append("not every dimension was scored exactly once")
        if any(not isinstance(r.get("score"), int) or "Stub judge" not in r["message"] for r in dims):
            failures.append("a dimension result lacks a numeric score or justification")
        if not any(r["check"] == "rubric:aggregate" for r in results):
            failures.append("no aggregate result")

        print("\n=== 3. Invalid judge replies are rejected (score 5, empty justification)")
        for bad in ({"score": 5, "justification": "x"}, {"score": 3, "justification": ""}):
            call_judge = lambda prompt, bad=bad: json.dumps(bad)
            try:
                check_dimension(rubric["dimensions"][0], "{}", retries=1)
                failures.append(f"accepted invalid judge reply {bad}")
            except RuntimeError as e:
                print(f"   rejected {bad}: {str(e)[:90]}")
    finally:
        call_judge = real_judge

    print("\nSELF-TEST " + ("PASSED" if not failures else "FAILED: " + "; ".join(failures)))
    return 0 if not failures else 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--self-test":
        sys.exit(self_test())
    if len(sys.argv) == 2 and sys.argv[1] == "--live-fixture":
        sys.exit(run_rubric_suite(build_d01_fixture(FIXTURE_DIR, valid=True)))
    if len(sys.argv) != 2:
        print("usage: test_rubric_suite.py <transcript_path> | --self-test | --live-fixture")
        sys.exit(2)
    sys.exit(run_rubric_suite(sys.argv[1]))
