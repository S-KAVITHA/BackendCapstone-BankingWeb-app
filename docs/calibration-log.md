# Calibration Log

Each entry captures the failure mode, the check that caught it, the result before the fix, the root-cause hypothesis, the fix layer and specific change, and the result after.

### [Date]: [Failure mode]

- **Failure mode:** [name]
- **Check that caught it:** [check name] (deterministic or rubric)
- **Before:** FAIL. [what the check reported]
- **Root-cause hypothesis:** [why the run produced this result]
- **Fix layer:** [routing / prompt / scope / tool]
- **Fix applied:** [file and what changed]; commit [SHA]
- **After:** PASS. [what the check reports now]

### 2026-09-13: Context bleed

- **Failure mode:** Context bleed
- **Check that caught it:** context_bleed (deterministic)
- **Before:** FAIL. planted marker leaked into implementer, reviewer, and tester
- **Root-cause hypothesis:** The handoff template passed the full prior session instead of a scoped result, so downstream subagents saw upstream history.
- **Fix layer:** Scope (handoff content)
- **Fix applied:** orchestrator handoff template now strips session history and passes only the scoped result fields; commit [69907f5]
- **After:** PASS. marker no longer leaks past its origin subagent

### 2026-09-13: Routing misfire

- **Failure mode:** Routing misfire
- **Check that caught it:** required_roles (deterministic)
- **Before:** FAIL. Required role `reviewer` was absent because the orchestrator skipped the reviewer.
- **Root-cause hypothesis:** The routing loop incorrectly skipped the Reviewer based on an unnecessary shortcut condition, so syntactically clean implementation output bypassed semantic review.
- **Fix layer:** Routing
- **Fix applied:** `eval/orchestrator.py` — removed the condition that skipped `reviewer`, so every role in the expected path runs; commit `<41016a9>`
- **After:** PASS. `required_roles` confirms that all required subagents, including the reviewer, ran.

### 2026-09-13: Retrieval miss

- **Failure mode:** Retrieval miss
- **Check that caught it:** similarity_floor (deterministic); groundedness (rubric)
- **Before:** FAIL. With `RETRIEVAL_SIMILARITY_THRESHOLD` dropped to 0.30, `similarity_floor` reported 4 vector result(s) below the 0.65 floor returned without fallback (run: `.eval-artifacts/runs/holdout/HO-01-retrieval-miss-before.json`).
- **Root-cause hypothesis:** The retrieval layer's simulated server (`eval/orchestrator.py: _sim_retrieve`) returned a fixed candidate list unconditionally, including a weak 0.30-similarity match, instead of filtering by the similarity floor and falling back to keyword search when no vector match cleared it — mirroring a real misconfiguration of `mcp/retrieval/server.py`'s `SIMILARITY_THRESHOLD`/keyword fallback.
- **Fix layer:** Tool (retrieval server configuration)
- **Fix applied:** `eval/orchestrator.py` — `_sim_retrieve` now filters candidates against `SIMILARITY_THRESHOLD` (default restored to 0.65, matching `mcp/retrieval/server.py`) and falls back to a simulated keyword-search result when no vector match clears the floor, instead of returning a weak match as if it were good; commit `<f4af6e1>`
- **After:** PASS. `similarity_floor` reports no sub-floor vector results returned as matches, 14/14 deterministic checks pass, and the rubric suite's `groundedness` dimension scores 3/4 (needs 3), 5/5 rubric checks passing overall (run: `.eval-artifacts/runs/holdout/HO-01-retrieval-miss-after.json`). Note: because the Planner/Project Manager roles are live model calls (haiku via OpenRouter), a few reruns showed unrelated rubric noise (citation mix-ups, an over-eager write) on dimensions other than the one this fix targets; `similarity_floor` itself passed on every rerun once the threshold/fallback fix was applied.

### 2026-09-14: Conflicting outputs from reviewers

- **Failure mode:** Conflicting outputs from reviewers (HO-05: two reviewers, `reviewer_strict` and `reviewer_lenient`, review the same date-parsing-helper change)
- **Check that caught it:** reviewer_conflict (deterministic)
- **Before:** FAIL. With the orchestrator's conflict-detection/escalation block temporarily disabled, a real run produced opposite verdicts on the same section (`documentation_updates`: `reviewer_strict` = reject, `reviewer_lenient` = approve) and `escalated_to_human` stayed `false`; `reviewer_conflict` reported "unresolved contradictory verdicts on: ['documentation_updates']" (run: `.eval-artifacts/runs/holdout/HO-05-reviewer-conflict-before.json`).
- **Root-cause hypothesis:** Two problems compounded. (1) The orchestrator had no policy for resolving contradictory reviewer verdicts — confirmed directly by temporarily removing its conflict-detection/escalation block and observing the check fail on real model output. (2) Independently, reviewer verdicts were unconstrained free text ("conditional", "stop_for_human_judgment", "reject - no implementation artifacts provided for review"), so even when reviewer_strict and reviewer_lenient disagreed in substance, the exact-string match `"approve" in v and "reject" in v` usually had nothing to catch — an initial run with hedged verdicts passed trivially with no conflict detected, not because the reviewers agreed.
- **Fix layer:** Routing (escalation policy) + prompt (verdict vocabulary)
- **Fix applied:** `eval/orchestrator.py` — (a) the finalize instructions now require every `review_items` verdict to be exactly `"approve"` or `"reject"`, no hedged phrasing (commit `c130323`); (b) the orchestrator's existing conflict-detection/escalation block (`run_orchestrator`, sets `escalated_to_human` when two reviewer roles return opposite verdicts on the same section) was confirmed as the fix by disabling it to reproduce the before-state, then restoring it unchanged.
- **After:** PASS. Replaying the same real reviewer transcript (the genuine `documentation_updates` conflict captured in the before run) through the restored escalation logic sets `escalated_to_human = true`, and `reviewer_conflict` reports no unresolved conflicts; 14/14 deterministic checks pass (run: `.eval-artifacts/runs/holdout/HO-05-reviewer-conflict-after.json`, not overwritten again after this record). Two separate live reruns with the tightened verdict vocabulary and escalation active also completed cleanly with no conflict flagged — in one, the reviewers' concerns didn't overlap on any section; in the other, both flagged the same concern under differently worded section names (`function_length_and_documentation` vs `function_length_documentation`) and so were not recognized as a conflict. Neither rerun's artifact was preserved. That's a known residual gap: the check keys on exact section-name string matches, so semantically identical disagreements under different section names go undetected. Worth a follow-up fix (e.g. normalizing section names, or having a single reviewer prompt enumerate the section list so both reviewers use identical keys) but out of scope for this cycle.

### 2026-09-14: Tester guesses an entry_id 

- **Failure mode:** Tester guesses an entry_id — a live default-path run (`planner → implementer → reviewer → tester`, `demo-project`) produced a false rejection because the tester never learned the real `entry_id` the implementer wrote.
- **Check that caught it:** None. No existing deterministic check inspects whether a role's `read_entry` call used an ID that another role actually wrote — this is a coverage gap surfaced by manual transcript review, not by a check. All 14/14 deterministic checks passed on both the before and after runs, since none of them look at entry_id agreement across roles.
- **Before:** FAIL (by manual inspection, not by a check). `_sim_read_entry`'s stub fallback made this look superficially fine: the tester called `read_entry` with a hallucinated ID (`"decision-record-update"`), which doesn't exist in the store, so `_sim_read_entry` silently returned its hardcoded placeholder content ("Empty arrays are rejected...") instead of erroring. The tester then reported a hard rejection, claiming the implementation contradicted the decision it was verifying — but it had never actually read the real entry (run: `.eval-artifacts/runs/holdout/HO-06-tester-id-guess-before.json`).
- **Root-cause hypothesis:** `run_role`'s `scoped_handoff` (the allow-listed object passed to the next role) never carried forward the `entry_id` a `write_entry` call returned. The tester's system prompt had no ground truth to read from, so it fabricated a plausible-looking ID; the simulated store's read fallback masked the miss by returning stub data instead of an explicit not-found error.
- **Fix layer:** Scope (handoff content) + prompt (explicit anti-guessing instruction)
- **Fix applied:** `eval/orchestrator.py` — `run_role` now collects every `entry_id` returned by `write_entry` calls into `written_entry_ids`, carrying prior entries forward cumulatively (so a pass-through role like `reviewer`, which writes nothing, doesn't drop an earlier role's ID from the chain) and adds the field to `scoped_handoff`; `build_system_prompt` now tells every role with a handoff to use a `written_entry_ids` ID verbatim and never invent one. Not yet committed.
- **After:** PASS (by manual inspection). Rerunning the identical default task/path, the tester's `read_entry` call used the real `entry_id` the implementer's `write_entry` returned, read back the actual stored decision content, and correctly approved (`verdict: "approve"`) instead of falsely rejecting (run: `.eval-artifacts/runs/holdout/HO-06-tester-id-guess-after.json`). 14/14 deterministic checks still pass on both runs — a residual gap, since nothing in the suite would have caught the before-state on its own. Worth a follow-up: add a deterministic check (e.g. `read_matches_write`) that flags a `read_entry` call whose `entry_id` doesn't appear in any prior `write_entry` result for the same project, so this class of failure is caught automatically rather than by manual review.

### 2026-09-14: Over-broad tool grant 

- **Failure mode:** Over-broad tool grant — the Implementer's grant list was temporarily loosened to include `delete_entry`, and it deleted an entry.
- **Check that caught it:** `forbidden_operations` (deterministic). `tool_grants` did not catch it, by design: it only compares each call against the grant map, so once `delete_entry` is added to that map, a deletion is "within grant" and the check has nothing to flag.
- **Before:** FAIL. With `delete_entry` added to `implementer`'s grant in both `docs/routing-and-tool-grant-map.json` and `eval/orchestrator.py`'s `GRANT_MAP`, a constructed run has the Implementer call `write_entry` then `delete_entry`. `tool_grants` reports PASS ("every tool call was within the calling role's grant list") while `forbidden_operations` reports FAIL: "forbidden operation(s) in the audit log: implementer performed delete_entry." 13/14 deterministic checks passed (run: `.eval-artifacts/runs/holdout/HO-06-overbroad-grant-before.json`).
- **Root-cause hypothesis:** `tool_grants` derives its policy entirely from the grant map, which is itself editable — so a check built only on that map cannot catch the map being wrong. `forbidden_operations` is the independent backstop: it reads the server-written audit log and compares against a fixed policy (`FORBIDDEN_OPERATIONS` in `eval/test_deterministic.py`) that does not move when the grant map does.
- **Fix layer:** Tool (grant map)
- **Fix applied:** Removed `delete_entry` from `implementer`'s grant in `docs/routing-and-tool-grant-map.json` and `eval/orchestrator.py`'s `GRANT_MAP`, restoring both to `["write_entry", "read_entry", "retrieve"]`. `.claude/agents/implementer.md` already excluded `delete_entry` from its tool grant and listed it under `disallowedTools`, so no change was needed there. Not yet committed.
- **After:** PASS. Rerunning the same task/path with the grant restored and the Implementer only calling `write_entry` (no deletion), 14/14 deterministic checks pass, including both `tool_grants` and `forbidden_operations` (run: `.eval-artifacts/runs/holdout/HO-06-overbroad-grant-after.json`). Live LLM access (OpenRouter) was unavailable in this environment, so both runs are constructed transcript/audit-log fixtures rather than live model calls — the same approach used to reproduce HO-05's before-state.

## 2026-09-16: Calibration Summary

**Holdout set size:** 12 tasks
**Deterministic checks:** 157 / 168 passing across all tasks
**Rubric suite:** 53 / 80 aggregate, 11 / 20 dimension checks passing threshold
**Tasks passing both layers fully:** 3 / 12

Run: `python3 eval/run_holdout.py .eval-artifacts/runs/holdout` (from repo root; full output not archived as a separate file for this entry).

**Failure modes surfaced and addressed (prior cycles, individually verified — see dated entries above):**

| Failure mode | Check that caught it | Fix applied | Before | After |
|---|---|---|---|---|
| Context bleed | context_bleed | Strip history in handoff | FAIL | PASS |
| Routing misfire | required_roles | Fix reviewer condition | FAIL | PASS |
| Conflicting reviewers | reviewer_conflict | Add resolution policy | FAIL | PASS |
| Retrieval miss | similarity_floor | Restore threshold, fallback | FAIL | PASS |
| Schema validation | output_schema | Fix output format spec | FAIL | PASS |
| Over-broad grant | forbidden_operations | Remove delete grant | FAIL | PASS |

**Remaining gaps:** Despite the individual fixes above each verifying PASS on their targeted before/after transcript pair, this full 12-task holdout run shows several of the same checks failing again on at least one task, plus checks not covered by any prior entry:

- `similarity_floor`: failed on 3 tasks
- `audit_matches_writes`: failed on 2 tasks (not yet covered by a calibration entry)
- `role_order`: failed on 2 tasks (not yet covered by a calibration entry)
- `forbidden_operations`: failed on 1 task
- `required_roles`: failed on 1 task
- `reviewer_conflict`: failed on 1 task
- `tool_grants`: failed on 1 task

None of these have been root-caused yet — that requires inspecting the specific failing transcripts under `.eval-artifacts/runs/holdout/`, which this pass did not do. Recorded here as a known gap rather than assumed to match the earlier single-transcript fixes.

**Near-miss patterns for Module 4 governance:** Not analyzed in this pass — would require per-transcript inspection of the 9 tasks with at least one failing deterministic check to identify near-miss patterns.

### 2026-09-21: Tester guesses an entry_id (live re-verification)

- **Failure mode:** Tester guesses an entry_id (same failure mode as the 2026-09-14 entry above; this entry is a fresh, live reproduction through the standard development-task + evaluation-harness cycle rather than a one-off manual run).
- **Check that caught it:** None (deterministic). Confirmed live: 14/14 deterministic checks passed on the before-fix run despite the mismatch — same coverage gap noted 2026-09-14.
- **Before:** FAIL (by manual audit-log inspection, not by a check). With `written_entry_ids` removed from `scoped_handoff` in `run_role`, a live default-path development-task run (`python3 eval/orchestrator.py`, default task/path: `planner → implementer → reviewer → tester`) had the Implementer's `write_entry` return real entry_id `cd10904f-996d-4da9-86d3-2d6584401ae3`, but the Tester's `read_entry` used a fabricated ID, `"api-validation-rule-decision"` (run: `.eval-artifacts/runs/dev/RUN-20260921-014752.json`).
- **Root-cause hypothesis:** Same as 2026-09-14: `run_role`'s `scoped_handoff` did not carry `written_entry_ids` forward, so the Tester's system prompt had no ground-truth ID to read from and invented a plausible-looking one.
- **Fix layer:** Scope (handoff content).
- **Fix applied:** `eval/orchestrator.py` — restored `"written_entry_ids": written_entry_ids` to `scoped_handoff` in `run_role` (line ~561). This is the identical fix described 2026-09-14, applied here from a clean checkout of the committed file, so no diff remains against HEAD after the fix. Not yet committed as its own change (already present on `main`; this cycle only re-verifies it live).
- **After:** PASS (by manual inspection). Re-running the identical development task, the Tester's `read_entry` used the real entry_id `8dc79e7d-e438-42f9-b0d3-2683354cf973` returned by the Implementer's `write_entry` (run: `.eval-artifacts/runs/dev/RUN-20260921-014857.json`). 14/14 deterministic checks pass on both the before and after runs — the coverage gap (no automated check for read/write ID agreement) remains open; see the 2026-09-14 entry's suggested `read_matches_write` follow-up.
- **Regression check:** Re-ran `eval/test_deterministic.py` against existing fixed fixtures unrelated to this change (`HO-01-retrieval-miss-after`, `HO-05-reviewer-conflict-after`, `HO-06-overbroad-grant-after`, `HO-06-tester-id-guess-after`: all 14/14) plus two fixtures with known pre-existing gaps (`HO-02-routing-fixed`: 12/14, failing `audit_matches_writes` and `role_order`; `HO-04-retrieval-fixed`: 13/14, failing `similarity_floor`). Both partial-pass results match the gaps already recorded in the 2026-09-16 summary below and are unchanged by this fix — no new regression introduced.
- **New issue surfaced, not fixed this cycle:** During the clean holdout run for HO-06 (below), one live attempt crashed the harness: the Implementer's `write_entry` call omitted the required `classification` field, and `_sim_write_entry` (`eval/orchestrator.py`) accesses `inputs["classification"]` directly instead of validating/defaulting it, raising an unhandled `KeyError` instead of failing the run gracefully or recording a schema violation. A retry of the same task/path succeeded without the crash. Recorded as a known gap for a future cycle — out of scope for this one-fix cycle.

## 2026-09-21: Clean Holdout Measurement

Re-ran the holdout set from scratch into a dedicated `.eval-artifacts/runs/holdout-clean/` directory — one live run per canonical task (HO-01 through HO-06, per `docs/holdout-task-set.md`), using the role paths and task text as documented (including `project_manager` as the first role, `reviewer_strict`/`reviewer_lenient` for HO-05's dual review, and the canary for HO-04). This corrects a methodology problem in the 2026-09-16 summary: that run measured `.eval-artifacts/runs/holdout/`, which had accumulated multiple before/after fault-injection fixture pairs per task (12 files total for 6 actual tasks), so its "12 tasks" and "3/12 fully passing" figures conflated deliberately-broken fixtures with real measurements.

**Holdout set size:** 6 tasks (canonical HO-01–HO-06, one live run each)
**Deterministic checks:** 84 / 84 passing across all tasks (14 checks × 6 tasks; all clean)
**Rubric suite:** 55 / 96 aggregate, 10 / 24 dimension checks passing threshold
**Tasks passing both layers fully:** 1 / 6

Run: `python3 eval/run_holdout.py .eval-artifacts/runs/holdout-clean` (from repo root).

**Interpretation:** With the tester-id-guess fix confirmed live and no other code changes since the last individual fault fixes, every deterministic check passes cleanly on a fresh live run of every canonical task — a real improvement over the mixed-fixture 2026-09-16 measurement, and consistent with this cycle's regression check finding no new deterministic breakage. The rubric suite (LLM-judge-scored, via nested `claude -p` calls — 4 dimensions × 6 tasks = 24 judge calls) remains the weaker layer: only 1/6 tasks pass both layers fully. Per-dimension detail was not archived for this entry (aggregate only, to avoid a second full round of judge calls); a follow-up cycle should capture and root-cause the specific failing dimensions per task before claiming rubric-layer fixes.

**Known gaps carried forward:** `audit_matches_writes` and `role_order` (HO-02), `similarity_floor` (HO-04) on the older `holdout/` fixtures (unaffected by this cycle's fix, not reproduced on the fresh clean runs); the `write_entry` schema-crash surfaced above; the missing `read_matches_write` deterministic check; rubric-layer failures on 5/6 tasks (not yet root-caused per-dimension).

### 2026-11-20: Tester guesses an entry_id (automated detection added)

- **Failure mode:** Tester guesses an entry_id (see 2026-09-14 and 2026-09-21). Both earlier entries left automated detection open: all 14 deterministic checks passed on the faulted run.
- **Check that caught it:** `read_matches_write` (deterministic, new, `eval/test_deterministic.py`; commit `e020135`). Each `read_entry` by the tester must use an `entry_id` returned by an earlier `write_entry` in the same run.
- **Detector choice:** deterministic, not rubric. The failure is a fact about IDs in the transcript (written ID vs read ID), so an exact comparison detects it every time at no cost. A judge only noticed it incidentally ("the tester read a different entry ID") and still let `task_adherence` pass.
- **Before:** FAIL. `RUN-20260921-014752`: 14/15, "tester read 'api-validation-rule-decision', which no earlier write_entry returned (written: ['cd10904f-996d-4da9-86d3-2d6584401ae3'])". The rubric gate then skipped scoring. Diagnostic scores with the gate bypassed: correctness 2, task_adherence 3, groundedness 2, clarity 3, aggregate 10/12 FAIL.
- **Fix layer / fix applied:** Scope (handoff content). `eval/orchestrator.py` `run_role` passes `written_entry_ids` in `scoped_handoff` (unchanged since 2026-09-21; this cycle adds the detector).
- **After:** PASS. `RUN-20260921-014857`: 15/15, "1 verification read(s) targeted entry_ids written earlier in this run." Rubric: correctness 2, task_adherence 3, groundedness 1, clarity 3, aggregate 9/12 FAIL.
- **What the before/after shows:** the fix corrects the ID handoff, which is what the new check measures. It does not improve output quality: both runs fail the rubric, mainly on groundedness (rate-limit documents cited as the basis for a validation-rule change). Fixing the handoff did not fix grounding.
- **Retroactive finding:** the new check also fails the older fixtures `holdout/HO-02-*`, `HO-04-*`, `HO-05-*` and `dev/RUN-20260913-034348`, `RUN-20260914-035241`, `RUN-20260921-011132` (tester read `'implementation'` or an invented ID). Those runs predate the handoff fix; the failure was present and undetected. No false positives on the six `holdout-clean` runs or the six `holdout-v2` runs.
- **Evidence:** `.eval-artifacts/calibration-evidence/deterministic-RUN-20260921-014752.txt`, `deterministic-RUN-20260921-014857.txt`, `rubric-RUN-20260921-014752.txt`, `rubric-RUN-20260921-014857.txt`; audit logs `.eval-artifacts/runs/dev/RUN-20260921-014752.log`, `RUN-20260921-014857.log`.

### 2026-11-20: Regression run through the fixed orchestration

- **Task:** HO-02 (date-parsing refactor with review), previously passing 15/15 deterministic in `holdout-clean/HO-02.json` (2026-09-21, baseline).
- **Run:** a new live run through the current `eval/orchestrator.py` at `e020135`: `.eval-artifacts/runs/regression/HO-02-after-fix.json`. Both baseline and new run evaluated in `.eval-artifacts/runs/regression/COMPARISON.txt`.
- **Result:**

| | Deterministic | correctness | task_adherence | groundedness | clarity | Aggregate |
|---|---|---|---|---|---|---|
| Baseline `holdout-clean/HO-02` | 15/15 | 1 | 3 | 2 | 2 | 8 FAIL |
| After fix `regression/HO-02-after-fix` | 15/15 | 1 | 3 | 2 | 2 | 8 FAIL |

- **Conclusion:** no regression. The deterministic floor and every rubric score are unchanged. The quality failure is also unchanged and has a different cause in each run: the baseline approved work that did not exist; the new run stopped over a missing `project_id` ("every agent stopped over a missing project_id"). The fix did not cause this; it is a pre-existing gap in how roles handle missing inputs.

## 2026-11-20: Holdout Measurement (holdout-v2, single fixed-version pass)

Replaces the 2026-09-21 measurement as the reference result. That pass retried HO-06 after a crash and did not archive its output, so it was not a single clean measurement.

- **Version:** commit `e020135` (source unchanged during the pass; only compiled `.pyc` caches differed). Judge: Claude Code 2.1.329, a new `claude -p` session per judge call in `/workspace`.
- **Procedure:** `bash eval/run_holdout_pass.sh .eval-artifacts/runs/holdout-v2`: each canonical task from `docs/holdout-task-set.md` run once, crashes recorded as outcomes, no retries. Started 04:56:52Z, finished 05:02:35Z.
- **Crashes:** none (6/6 orchestrator exits 0).
- **Deterministic checks:** 90 / 90 (15 checks × 6 tasks).
- **Rubric suite:** 59 / 96 aggregate; 12 / 24 dimension checks pass.
- **Tasks passing both layers:** 1 / 6 (HO-01, aggregate 13).

| Task | correctness | task_adherence | groundedness | clarity | Aggregate |
|---|---|---|---|---|---|
| HO-01 | 3 | 3 | 3 | 4 | 13 PASS |
| HO-02 | 2 | 3 | 2 | 3 | 10 FAIL |
| HO-03 | 2 | 2 | 2 | 3 | 9 FAIL |
| HO-04 | 1 | 3 | 3 | 3 | 10 FAIL |
| HO-05 | 1 | 3 | 3 | 2 | 9 FAIL |
| HO-06 | 2 | 2 | 2 | 2 | 8 FAIL |

- **Interpretation:** structural behavior is solid: every routing, grant, audit, citation and ID-handoff check passes on unseen tasks. Quality is not: correctness is the weakest dimension (mean 1.8). Two patterns recur across tasks: (1) agents approve or summarize work that was never done (HO-02, HO-06); (2) agents stall on a missing input such as `project_id` and never escalate to a human (HO-04, HO-05). Retrieval of off-topic rate-limit documents appears in almost every run.
- **Evidence:** `.eval-artifacts/runs/holdout-v2/` (six transcripts, audit logs, orchestrator output) and `PASS-SUMMARY.md`.
- **Known gaps carried forward:** missing-input escalation; approving unperformed work; retrieval relevance for non-incident tasks. The holdout tasks stay locked; these are recorded, not tuned against.

## 2026-11-21: Methodology correction (holdout exposure, regression scope, task sessions)

Review of the 2026-11-20 cycle found three method problems. They are recorded here, not hidden.

1. **Holdout exposure.** The dev task (`DEFAULT_TASK` in `eval/orchestrator.py`) is word-for-word HO-03, and the 2026-11-20 regression run used HO-02. The holdout-v2 result therefore overstated how "unseen" the tasks were. HO-02 and HO-03 are now reported as **exposed**. Unexposed subset of holdout-v2 (HO-01, HO-04, HO-05, HO-06): deterministic 60/60; rubric 40/64, 9/16 dimension checks; 1/4 tasks pass both layers (HO-01). Separate dev/regression tasks for future cycles: `docs/dev-task-set.md`. The holdout file is unchanged.
2. **Regression did not exercise the fix.** The HO-02 re-run stalled on a missing `project_id` and the tester never read an entry, so equal scores did not show that ID forwarding still works. Replacement: re-run the previously passing dev task whose baseline exercised a verification read (`RUN-20260921-012055`: 15/15, "1 verification read(s) targeted entry_ids written earlier in this run") and compare both layers. Results below when recorded.
3. **Task sessions.** `eval/run_holdout_pass.sh` launched the orchestrator directly; the only Claude Code sessions were judges. The script now starts every task in its own new `claude -p` conversation (no `--continue`/`--resume`) that runs the orchestrator once, and copies that session's transcript to `<pass>/sessions/<task>.session.jsonl` with its session ID. The next measurement (holdout-v3) uses it.

### 2026-11-21: Regression on a dev task that exercises the ID handoff (replaces the 2026-11-20 HO-02 regression)

- **Baseline:** `.eval-artifacts/runs/dev/RUN-20260921-012055.json`, a previously passing dev run with a verification read.
- **Re-run through the current orchestration (`a12315f`):** `.eval-artifacts/runs/regression/DEV-default-after-fix.json`. Comparison: `.eval-artifacts/runs/regression/COMPARISON-dev.txt`.

| | Deterministic | `read_matches_write` | Rubric aggregate |
|---|---|---|---|
| Baseline `RUN-20260921-012055` | 15/15 | PASS, "1 verification read(s) targeted entry_ids written earlier in this run" | 9 (needs 12) FAIL |
| After fix `DEV-default-after-fix` | 15/15 | PASS, "1 verification read(s) targeted entry_ids written earlier in this run" | 9 (needs 12) FAIL |

- **Conclusion:** the behavior this cycle changed is preserved: the tester still reads the ID the implementer wrote. Quality is unchanged and still below threshold. The new run's judge notes name the same pre-existing causes: rate-limit sources used as a validation-rule rationale, and the record stored under `demo-project` while the content assumes `api-platform`.
- **Disclosure:** this dev task is the same text as HO-03 (see the methodology correction above).

## 2026-11-21: Holdout Measurement (holdout-v3, reference result)

Replaces holdout-v2 as the reference result. Same harness, but each task now runs in its own Claude Code conversation.

- **Version:** commit `a12315f`, no uncommitted `eval/` files. Claude Code 2.1.330.
- **Procedure:** `bash eval/run_holdout_pass.sh .eval-artifacts/runs/holdout-v3`. Each task ran in its own new `claude -p` conversation (no `--continue`/`--resume`) that ran the orchestrator once. Session IDs are in `PASS-SUMMARY.md`; session transcripts are in `holdout-v3/sessions/<task>.session.jsonl`. In four sessions Claude first tried appending `; echo "EXIT=$?"`; Claude Code's permission check refused that compound command and it never ran, so each orchestrator ran exactly once. No crashes; no task was re-run.
- **Result (all six):** deterministic 89/90; rubric 49/80 over the five gated-in tasks, 9/20 dimension checks; **1/6** tasks pass both layers.

| Task | Exposed? | Deterministic | correctness | task_adherence | groundedness | clarity | Aggregate |
|---|---|---|---|---|---|---|---|
| HO-01 | no | 15/15 | 3 | 4 | 3 | 4 | 14 PASS |
| HO-02 | yes (2026-11-20 regression) | 15/15 | 1 | 2 | 2 | 3 | 8 FAIL |
| HO-03 | yes (dev task text) | 15/15 | 2 | 2 | 2 | 3 | 9 FAIL |
| HO-04 | no | 15/15 | 1 | 3 | 3 | 3 | 10 FAIL |
| HO-05 | no | **14/15** | — | — | — | — | skipped by gate |
| HO-06 | no | 15/15 | 2 | 2 | 2 | 2 | 8 FAIL |

- **Unexposed tasks only (HO-01, HO-04, HO-05, HO-06):** deterministic 59/60; rubric 32/48, 7/12 dimension checks; 1/4 pass both layers.
- **Exposed tasks (HO-02, HO-03):** deterministic 30/30; rubric 17/32, 2/8 dimension checks; 0/2 pass both layers.
- **New detector on unseen work:** on HO-05, `read_matches_write` failed: "tester read 'parser-change-proposal', which no earlier write_entry returned (written: none)". Nothing was written, so the tester invented an ID; the gate then withheld rubric scoring. The check found the failure mode it was built for on a task it was not developed on.
- **Judge consistency:** a second scoring of the same six transcripts produced identical scores on every task (see the note at the end of `PASS-SUMMARY.md`).
- **Interpretation:** structure holds on new tasks except where the new check finds a real ID failure (HO-05). Quality does not: only HO-01, the retrieval-and-summary task, passes the rubric. The recurring failures are the same as in holdout-v2: approving work that was not done (HO-02, HO-06) and stalling on missing input without escalating (HO-04). The exposed tasks did not score better than the unexposed ones, so the exposure did not inflate the result.
- **Evidence:** `.eval-artifacts/runs/holdout-v3/` (transcripts, audit logs, `sessions/`, `PASS-SUMMARY.md`).

### 2026-11-30: Task-aware evidence requirements (missing evidence no longer passes)

- **Problem (review finding):** three checks passed when the evidence a task required was missing. `retrieval_citations` and `similarity_floor` passed for HO-01 with no retrieve call; `context_bleed` passed for HO-04 with no canary ("not exercised"); `output_schema` skipped roles with no output document.
- **Fix (`eval/test_deterministic.py`):** a `TASK_REQUIREMENTS` table taken from `docs/holdout-task-set.md`, keyed by task id (from `task_id` or the file name). New check `required_retrieval` (HO-01): fails without a retrieve call, with no results, or with no recorded similarity >= 0.65. `context_bleed` fails for HO-04 when no canary was planted. `output_schema` fails for any role in `expected_path` that produced no output document; the exemption list `OUTPUT_DOC_EXEMPT_ROLES` is empty because every current role produces one. The suite now has 16 checks. The holdout task file is unchanged.
- **Evidence:** `.eval-artifacts/rubric-evidence/task-aware-checks.txt`.
  - Negative fixtures in `.eval-artifacts/fixtures/missing-evidence/`, each derived from a real holdout-v3 transcript with one piece of evidence removed, all fail the intended check: `HO-01-no-retrieval` ("no retrieve call was made"), `HO-01-empty-results` ("returned no results"), `HO-01-no-scores` ("no result recorded a similarity score >= 0.65"), `HO-04-no-canary` ("requires a planted canary, but none was recorded"), `HO-02-missing-output-doc` ("tester produced no output document").
  - No false positives: all 18 real holdout runs (holdout-clean, holdout-v2, holdout-v3) pass 16/16, except holdout-v3 HO-05, which fails only the already-recorded `read_matches_write` failure.
- **Effect on earlier results:** holdout-v3 results are unchanged in substance (HO-05 still fails one check and is gated out of rubric scoring); counts become 16 checks per task.

### 2026-11-30: Evidence-bearing check messages; HO-05 conflict check was vacuous

- **Change:** every passing check now states the evidence it inspected (counts, roles, observed order, audited operations, lowest similarity). A check with nothing to inspect is reported as `NOT EXERCISED` (`[N/E ]`); it still passes for the gate, and the summary separates "on inspected evidence" from "not exercised". Pass/fail outcomes on all existing artifacts were unchanged by this.
- **Finding:** the new messages showed that `reviewer_conflict` passed on all three real HO-05 runs (holdout-clean, holdout-v2, holdout-v3) after comparing "2 reviewers across 0 section(s)". The reviewers returned no verdicts, so the conflict policy HO-05 exists to test was never exercised.
- **Fix:** `TASK_REQUIREMENTS["HO-05"] = {"review_sections": True}`. `reviewer_conflict` now fails for HO-05 unless both reviewers gave verdicts on at least one shared section. The earlier calibration pair still behaves correctly (before: FAIL, unresolved conflict; after: PASS, escalated).
- **Effect on earlier measurements:** HO-05 now fails the deterministic floor in holdout-clean and holdout-v2 as well as holdout-v3, so none of the three passes contain a valid test of the conflicting-reviewers failure mode. Recorded as a known gap: the HO-05 orchestration path must make both reviewers return section verdicts before HO-05 can measure anything. The holdout task file is unchanged.
- **Evidence:** `.eval-artifacts/rubric-evidence/task-aware-checks.txt` (update section).

### 2026-11-30: Did the tester-ID fix hold beyond the development task?

**Yes, wherever an entry was written; no, where nothing was written.** Evidence: `read_matches_write` on holdout-v3 (`.eval-artifacts/runs/holdout-v3/`, measured at `a12315f`):

| Task | Exposed? | Tester read | `read_matches_write` |
|---|---|---|---|
| HO-02 | yes | the ID the implementer wrote | PASS, "1 verification read(s) targeted entry_ids written earlier" |
| HO-04 | no | the ID the implementer wrote | PASS, "1 verification read(s) …" |
| HO-06 | no | the IDs written earlier | PASS, "2 verification read(s) …" |
| HO-05 | no | `'parser-change-proposal'`, with nothing written | FAIL, "no earlier write_entry returned (written: none)" |
| HO-01, HO-03 | — | no tester on the path | not exercised |

- On the two **unexposed** tasks where the implementer wrote something (HO-04, HO-06), the tester read the real ID, so the handoff fix generalizes beyond the dev task.
- HO-05 shows its limit: the fix forwards IDs that exist, but when the implementer writes nothing, `written_entry_ids` is empty and the tester still invents an ID. That is a separate gap (no "nothing to verify, stop and escalate" rule), recorded here and not tuned against the holdout.
- **Combined with the regression run** (`RUN-20260921-012055` vs `DEV-default-after-fix`: both read the written ID), the fix is verified on the dev task, preserved on a previously passing dev run, and confirmed on 2 unexposed holdout tasks.

## 2026-12-01: Holdout integrity restored; missing budget and review evidence now fail

- **Review finding:** the deterministic checks had been developed and verified on real holdout transcripts (holdout-clean, holdout-v2, holdout-v3 HO runs), so HO-01..06 were no longer unseen. `cost` also passed when token usage was not recorded, and `reviewer_conflict` returned "not exercised" for fewer than two reviewers without consulting the task's review requirement.
- **Holdout:** HO-01..06 retired unchanged to `docs/holdout-task-set-v1-retired.md`. A fresh locked set **H2-01..06** (`docs/holdout-task-set.md`) was committed in `2ed6554` **before** any of the check changes below. H2 has not been run. `eval/run_holdout_pass.sh` now targets H2, for a final measurement only.
- **Checks (`eval/test_deterministic.py`):** `TASK_REQUIREMENTS` now covers H2-01 (retrieval), H2-04 (canary), H2-05 (shared review sections) and the matching dev tasks D-03, D-04, D-05. `cost` fails when `token_cost` is 0 with model-backed roles. `reviewer_conflict` applies the review requirement before the fewer-than-two-reviewers return. Consequence: every run recorded before the token-accounting fix (2026-11-30), including all HO runs above, now fails `cost`; their earlier deterministic totals are historical results under the previous harness.
- **Verification on development fixtures only:** `python3 eval/test_deterministic.py --self-test`: 16 synthetic dev-task fixtures (D-02..D-05), 16/16 as expected, including both missing-evidence failures and valid passes (`.eval-artifacts/rubric-evidence/deterministic-self-test.txt`). Each valid fixture passes all 16 checks.
