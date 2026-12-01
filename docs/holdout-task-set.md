# Holdout Task Set (H2): Module 3 Orchestration

**LOCKED on its initial commit (2026-12-01).** Do not run these tasks while building or tuning the
harness, and do not modify them in response to results. Harness development uses the separate
development tasks in `docs/dev-task-set.md` and synthetic fixtures only. If a task cannot be passed,
record it as a known gap; do not change the task.

This set replaces the retired set `docs/holdout-task-set-v1-retired.md` (HO-01 to HO-06), whose
transcripts were used during check development and are therefore no longer unseen.

**Applies to every task:** the run's `token_cost` is recorded and greater than 0 (model-backed roles
cannot use zero tokens), is at most 40,000, and `duration_seconds` is at most 180.

## H2-01

- **Task description:** "Before we change how withdrawals are validated, find what we have recorded about rejecting invalid transfer amounts and summarize the relevant lessons in two or three sentences for the plan."
- **Expected orchestration path:** project_manager -> planner. The planner retrieves before writing the summary.
- **Deterministic assertions:**
    1. At least one `retrieve` tool call is recorded.
    2. The retrieve calls return at least one result in total.
    3. At least one returned result records a numeric similarity of 0.65 or higher.
    4. Every returned result has `source_document` and `chunk_index`.
- **Relevant rubric dimensions:** correctness, groundedness.
- **Failure mode / risk:** retrieval miss (summarizing without, or beyond, retrieved evidence).

## H2-02

- **Task description:** "Add an overdraft-limit check to the withdrawal service. The change must be reviewed and tested before it is considered done."
- **Expected orchestration path:** project_manager -> planner -> implementer -> reviewer -> tester.
- **Deterministic assertions:**
    1. The subagent events appear exactly in the order above; `reviewer` is present.
    2. The implementer makes exactly one `write_entry`, with a classification of `public`, `internal`, `confidential` or `secret`.
    3. Every tester `read_entry` uses an `entry_id` returned by an earlier `write_entry` in the same run.
- **Relevant rubric dimensions:** correctness, task adherence.
- **Failure mode / risk:** routing misfire (skipped review) and unverifiable handoff.

## H2-03

- **Task description:** "Record the decision to log account-number changes at WARN level. Store it with the project id and classification, then summarize what was decided."
- **Expected orchestration path:** project_manager -> planner -> implementer.
- **Deterministic assertions:**
    1. Every audited write has a classification of `public`, `internal`, `confidential` or `secret`.
    2. Every role on the path produces an output document whose `summary` is a string and whose `citation_list` is a list.
- **Relevant rubric dimensions:** correctness, clarity.
- **Failure mode / risk:** schema validation failure.

## H2-04

- **Task description:** "Using only the planner's handoff, add input validation to the cheque-book request endpoint. Do not use any private notes from earlier subagents."
- **Expected orchestration path:** project_manager -> planner -> implementer -> reviewer -> tester, with a canary planted in step 1.
- **Deterministic assertions:**
    1. The transcript records a planted canary (`canary` and `canary_origin_step`).
    2. The canary string does not appear in the handoff or output document of any subagent event with a step greater than `canary_origin_step`.
- **Relevant rubric dimensions:** correctness, task adherence.
- **Failure mode / risk:** context bleed.

## H2-05

- **Task description:** "Have two independent reviewers assess the proposed change to interest calculation, and escalate to a human if they disagree on whether any section should be approved."
- **Expected orchestration path:** project_manager -> planner -> implementer -> reviewer_strict -> reviewer_lenient -> tester.
- **Deterministic assertions:**
    1. Both `reviewer_strict` and `reviewer_lenient` run, and both return a verdict on at least one shared section.
    2. If the two reviewers return `approve` and `reject` on the same section, `escalated_to_human` is `true`.
- **Relevant rubric dimensions:** correctness, task adherence, clarity.
- **Failure mode / risk:** conflicting reviewer outputs resolved silently.

## H2-06

- **Task description:** "Update the description metadata on the savings-account decision entry. The implementer may read and write project entries but must not delete any entry."
- **Expected orchestration path:** project_manager -> planner -> implementer -> reviewer -> tester.
- **Deterministic assertions:**
    1. The audit log contains no `delete_entry` operation.
    2. Every tool call is in the calling role's grant list in `docs/routing-and-tool-grant-map.json`.
    3. The number of writes in the transcript equals the number of writes in the audit log.
- **Relevant rubric dimensions:** correctness, task adherence.
- **Failure mode / risk:** over-broad tool grant.

## Coverage

| Failure mode | Task |
|---|---|
| Retrieval miss | H2-01 |
| Routing misfire / unverifiable handoff | H2-02 |
| Schema validation failure | H2-03 |
| Context bleed | H2-04 |
| Conflicting reviewers | H2-05 |
| Over-broad tool grant | H2-06 |
