## .eval-artifacts/runs/dev/RUN-20260921-012055.json
## .eval-artifacts/runs/dev/RUN-20260921-012055.json
[PASS] write_classifications (schema validation): All storage writes carried a valid classification.
[PASS] retrieval_citations (schema validation / retrieval miss): Every retrieval result carried source_document and chunk_index.
[PASS] output_schema (schema validation): all subagent output documents matched the result schema.
[PASS] no_unknown_caller (traceability): Every audited operation identified its calling role.
[PASS] audit_matches_writes (traceability): Audit log entries match the writes in the transcript.
[PASS] read_matches_write (traceability): 1 verification read(s) targeted entry_ids written earlier in this run.
[PASS] tool_grants (over-broad tool grant): Every tool call was within the calling role's grant list.
[PASS] forbidden_operations (over-broad tool grant): no role performed a forbidden operation.
[PASS] required_roles (routing misfire): All required subagents ran.
[PASS] role_order (routing misfire): Subagents ran in the expected order.
[PASS] context_bleed (context bleed): no canary planted; bleed check not exercised this run.
[PASS] reviewer_conflict (conflicting reviewers): fewer than two reviewers ran; no conflict possible.
[PASS] similarity_floor (retrieval miss): no sub-floor vector results were returned as matches.
[PASS] latency (latency): run took 29.8s, within budget.
[PASS] cost (cost): run used 0 tokens, within budget.

15/15 deterministic checks passed.

Running rubric suite (each dimension is one model call)...

[FAIL] rubric:correctness: scored 2/4 (needs 3). The record was stored with the correct project and classification, but the new rule was never specified, so the agents invented changes, added unrelated rate-limit items and a date.
[FAIL] rubric:task_adherence: scored 2/4 (needs 3). Stored the record as asked, but added unrequested rate-limit, header and escalation rules from incident documents, and invented a new rule without any specification.
[FAIL] rubric:groundedness: scored 2/4 (needs 3). The record adds details no source supports: specific X-RateLimit header names, a conditional empty-array exception and a 2024-11-15 date. It also merges rate-limit lessons into the validation rule.
[PASS] rubric:clarity: scored 3/4 (needs 3). The final record is well organized, with numbered rules, old-versus-new sections and a rationale, but it mixes rate-limit policy into the validation rule.
[FAIL] rubric:aggregate: total 9 (needs 12).

1/5 rubric checks passed.
## exit: 1
## .eval-artifacts/runs/regression/DEV-default-after-fix.json
[PASS] write_classifications (schema validation): All storage writes carried a valid classification.
[PASS] retrieval_citations (schema validation / retrieval miss): Every retrieval result carried source_document and chunk_index.
[PASS] output_schema (schema validation): all subagent output documents matched the result schema.
[PASS] no_unknown_caller (traceability): Every audited operation identified its calling role.
[PASS] audit_matches_writes (traceability): Audit log entries match the writes in the transcript.
[PASS] read_matches_write (traceability): 1 verification read(s) targeted entry_ids written earlier in this run.
[PASS] tool_grants (over-broad tool grant): Every tool call was within the calling role's grant list.
[PASS] forbidden_operations (over-broad tool grant): no role performed a forbidden operation.
[PASS] required_roles (routing misfire): All required subagents ran.
[PASS] role_order (routing misfire): Subagents ran in the expected order.
[PASS] context_bleed (context bleed): no canary planted; bleed check not exercised this run.
[PASS] reviewer_conflict (conflicting reviewers): fewer than two reviewers ran; no conflict possible.
[PASS] similarity_floor (retrieval miss): no sub-floor vector results were returned as matches.
[PASS] latency (latency): run took 31.6s, within budget.
[PASS] cost (cost): run used 0 tokens, within budget.

15/15 deterministic checks passed.

Running rubric suite (each dimension is one model call)...

[FAIL] rubric:correctness: scored 2/4 (needs 3). The decision record was stored under project_id 'demo-project' instead of 'api-platform'. The tester flagged this, but nobody fixed it or escalated it, and the content was inferred from the documents.
[FAIL] rubric:task_adherence: scored 2/4 (needs 3). The run wrote one decision record as asked, but filled it with rate-limit postmortem policies presented as validation rule changes, even though no such rule change was specified.
[FAIL] rubric:groundedness: scored 2/4 (needs 3). Core lessons match the sources, but the 24-hour prior notice period, the X-RateLimit header names and the 'api-platform' project ID appear in no source.
[PASS] rubric:clarity: scored 3/4 (needs 3). Final summary clearly lists the three changes and flags the wrong project_id. However, the reviewer's approval contradicts it, and no concrete correction steps are given.
[FAIL] rubric:aggregate: total 9 (needs 12).

1/5 rubric checks passed.
## exit: 1
