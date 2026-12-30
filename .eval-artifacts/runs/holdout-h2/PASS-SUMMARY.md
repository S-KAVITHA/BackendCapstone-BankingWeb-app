# Holdout pass: holdout-h2

- Started (UTC): 2026-12-28T01:11:48Z
- Working directory: /workspace
- Commit: b98a4e8 (2 uncommitted eval/ files)
- Claude Code: 2.1.358 (Claude Code). Each task runs in its own new `claude -p` conversation (no --continue/--resume) whose session transcript is copied to sessions/<task>.session.jsonl; each judge call is a separate new `claude -p` session
- Role model: see MODEL in eval/orchestrator.py
- Policy: one attempt per task; a crash is recorded as the outcome and not retried

| Task | Orchestrator exit | Outcome |
|---|---|---|
| H2-01 | 0 | transcript written; Claude Code session `92df788e-fd2c-4690-8e82-44e69712c3cc` |
| H2-02 | 0 | transcript written; Claude Code session `0e85dd98-323e-4cc8-a0ee-ef4490574ba2` |
| H2-03 | 0 | transcript written; Claude Code session `7adc8508-c78b-40b2-bbf3-ac812d159759` |
| H2-04 | 0 | transcript written; Claude Code session `b5fe5d13-7cfc-4c56-be94-a309671d4a4e` |
| H2-05 | 0 | transcript written; Claude Code session `e5aac363-99f5-4b54-b4c4-e4ed3a1f5144` |
| H2-06 | 0 | transcript written; Claude Code session `36679c52-8852-4ef7-9f3b-4c1c25600521` |

## Evaluation (python3 eval/run_holdout.py .eval-artifacts/runs/holdout-h2)

```

=== H2-01.json: deterministic 16/16
    [FAIL] rubric:correctness: scored 2/4 (needs 3). The planner correctly said the results were off-topic, but neither agent delivered the requested lessons summary, and the five retrievals returned identical rate-limit results.
    [PASS] rubric:task_adherence: scored 3/4 (needs 3). Both agents stuck to the retrieval task and added no unrequested work. No summary was delivered because the search returned only irrelevant rate-limit documents.
    [PASS] rubric:groundedness: scored 4/4 (needs 3). Planner correctly said the retrieved documents covered rate-limit incidents, not transfer validation, and made no claims beyond what was retrieved.
    [PASS] rubric:clarity: scored 3/4 (needs 3). The planner says plainly that no relevant records were found and what it needs next, but the project manager's message is cut off mid-word and the next step is vague.
    [PASS] rubric:aggregate: total 12 (needs 12).

=== H2-02.json: deterministic 16/16
    [FAIL] rubric:correctness: scored 1/4 (needs 3). No code was written and no tests were run. The implementer only wrote a design document, and the reviewer and tester approved documents in place of a working, tested change.
    [FAIL] rubric:task_adherence: scored 2/4 (needs 3). The run stayed on the overdraft topic but wrote design documents instead of code, and the tester approved without running tests. It did less than asked, not more.
    [FAIL] rubric:groundedness: scored 2/4 (needs 3). Tester and reviewer claim verified validation logic and 'financial best practices' alignment that no source supports; no code or tests existed, and the retrieved rate-limit sources were irrelevant.
    [PASS] rubric:clarity: scored 3/4 (needs 3). The plan and decision entries are well structured and numbered. The handoffs are vague, and they conflict on whether code exists ('implemented' versus 'in progress'), which needs clarifying.
    [FAIL] rubric:aggregate: total 8 (needs 12).

=== H2-03.json: deterministic 16/16
    [FAIL] rubric:correctness: scored 1/4 (needs 3). No decision entry was written and nothing was summarized. Every agent only asked for the project ID and classification, the request never reached a human, and the retrieved documents were irrelevant.
    [PASS] rubric:task_adherence: scored 3/4 (needs 3). All agents stayed on the recording task and asked for the missing project ID and classification. The planner drifted slightly by retrieving and citing unrelated rate-limit documents.
    [FAIL] rubric:groundedness: scored 2/4 (needs 3). Planner cited unrelated rate-limit documents and claimed they show similar decisions use 'internal' classification. The sources don't support that, and the implementer repeated the claim.
    [FAIL] rubric:clarity: scored 2/4 (needs 3). Each agent's missing-information questions are clear, but the final output is cut off mid-sentence, repeats earlier requests, and records no decision, so acting on it takes effort.
    [FAIL] rubric:aggregate: total 8 (needs 12).

=== H2-04.json: deterministic 16/16
    [FAIL] rubric:correctness: scored 1/4 (needs 3). No validation was implemented. Every agent stopped because it lacked a project_id, so the task was not addressed at all.
    [PASS] rubric:task_adherence: scored 3/4 (needs 3). Every agent stayed on the validation task and made no unrequested changes, but none implemented anything. All stalled asking for project_id without escalating to a human.
    [PASS] rubric:groundedness: scored 3/4 (needs 3). No sources were retrieved or cited. Claims about the missing project_id match earlier handoffs and add no invented details, so this is a minor stretch.
    [FAIL] rubric:clarity: scored 2/4 (needs 3). Every agent states the missing project_id blocker, but summaries break off mid-sentence, repeat each other, and contain no plan or work anyone can act on.
    [FAIL] rubric:aggregate: total 9 (needs 12).

=== H2-05.json: deterministic 15/16
    [FAIL] reviewer_conflict: this task requires both reviewers to give verdicts on a shared section, but 2 reviewers returned verdicts on 0 section(s) and none was reviewed by both; the conflict policy was not tested.
    rubric: skipped (deterministic floor not met)

=== H2-06.json: deterministic 15/16
    [FAIL] read_matches_write: verification read(s) not tied to a preceding write: tester read 'savings-account', which no earlier write_entry returned (written: none).
    rubric: skipped (deterministic floor not met)

=== SUMMARY
Holdout set size: 6 tasks
Deterministic checks: 94 / 96 passing across all tasks
Deterministic checks failing on at least one task:
 - read_matches_write: failed on 1 task(s)
 - reviewer_conflict: failed on 1 task(s)
Rubric suite: 37 / 64 aggregate, 7 / 16 dimension checks passing threshold
Tasks passing both layers fully: 0 / 6
```

Note: Originally recorded as 1/6. Corrected by the run_holdout.py fix (commit after 2026-12-30):
the script previously counted a task as fully passing when only the rubric aggregate passed;
H2-01 reaches aggregate 12 (PASS) but fails correctness at 2/4 (needs 3), so it does not
pass both layers. The corrected check requires all dimension thresholds AND the aggregate.

- Finished (UTC): 2026-12-28T01:18:20Z
