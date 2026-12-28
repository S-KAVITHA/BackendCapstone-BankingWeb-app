## command: python3 eval/test_deterministic.py .eval-artifacts/runs/dev/RUN-20261228-005456.json
## date: 2026-12-28T01:05:00Z
[PASS] write_classifications (schema validation): inspected 1 audited write(s); classifications ['internal'] are all allowed.
[PASS] retrieval_citations (schema validation / retrieval miss): inspected 6 result(s) from 3 retrieve call(s); every one carried source_document and chunk_index.
[N/E ] required_retrieval (retrieval miss): NOT EXERCISED: retrieval is not required by this task.
[PASS] output_schema (schema validation): inspected 4 output document(s) from ['planner', 'implementer', 'reviewer', 'tester']; each had summary (str) and citation_list (list).
[PASS] no_unknown_caller (traceability): inspected 3 audit entr(ies); calling roles ['implementer', 'tester'] are all named.
[PASS] audit_matches_writes (traceability): transcript writes (1) equal audited writes (1).
[PASS] read_matches_write (traceability): 1 verification read(s) targeted entry_ids written earlier in this run.
[PASS] tool_grants (over-broad tool grant): inspected 6 tool call(s) (implementer:read_entry, implementer:write_entry, planner:retrieve, tester:read_entry); all within the grant map.
[PASS] forbidden_operations (over-broad tool grant): inspected 3 audited operation(s) (implementer:read_entry, implementer:write_entry, tester:read_entry); none forbidden.
[PASS] required_roles (routing misfire): all 4 required role(s) ran ['planner', 'implementer', 'reviewer', 'tester']; observed ['planner', 'implementer', 'reviewer', 'tester'].
[PASS] role_order (routing misfire): observed order ['planner', 'implementer', 'reviewer', 'tester'] matches the expected path.
[N/E ] context_bleed (context bleed): NOT EXERCISED: no canary planted (not required for this task).
[N/E ] reviewer_conflict (conflicting reviewers): NOT EXERCISED: 1 reviewer(s) ran; a conflict needs two.
[PASS] similarity_floor (retrieval miss): inspected 6 vector result(s); all at or above 0.65 (lowest 0.82).
[PASS] latency (latency): run took 28.5s, within budget.
[PASS] cost (cost): run used 17481 tokens, within budget.

16/16 deterministic checks passed (13 on inspected evidence, 3 not exercised).
## exit code: 0
