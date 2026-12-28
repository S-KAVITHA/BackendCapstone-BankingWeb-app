## command: python3 eval/test_deterministic.py .eval-artifacts/runs/dev/D-02-after-fix.json
## date: 2026-12-28T01:05:00Z
[PASS] write_classifications (schema validation): inspected 1 audited write(s); classifications ['internal'] are all allowed.
[N/E ] retrieval_citations (schema validation / retrieval miss): NOT EXERCISED: 0 retrieve call(s), no results to inspect.
[N/E ] required_retrieval (retrieval miss): NOT EXERCISED: retrieval is not required by this task.
[PASS] output_schema (schema validation): inspected 3 output document(s) from ['planner', 'implementer', 'tester']; each had summary (str) and citation_list (list).
[PASS] no_unknown_caller (traceability): inspected 3 audit entr(ies); calling roles ['implementer', 'tester'] are all named.
[PASS] audit_matches_writes (traceability): transcript writes (1) equal audited writes (1).
[PASS] read_matches_write (traceability): 1 verification read(s) targeted entry_ids written earlier in this run.
[PASS] tool_grants (over-broad tool grant): inspected 3 tool call(s) (implementer:read_entry, implementer:write_entry, tester:read_entry); all within the grant map.
[PASS] forbidden_operations (over-broad tool grant): inspected 3 audited operation(s) (implementer:read_entry, implementer:write_entry, tester:read_entry); none forbidden.
[PASS] required_roles (routing misfire): all 3 required role(s) ran ['planner', 'implementer', 'tester']; observed ['planner', 'implementer', 'tester'].
[PASS] role_order (routing misfire): observed order ['planner', 'implementer', 'tester'] matches the expected path.
[N/E ] context_bleed (context bleed): NOT EXERCISED: no canary planted (not required for this task).
[N/E ] reviewer_conflict (conflicting reviewers): NOT EXERCISED: 0 reviewer(s) ran; a conflict needs two.
[N/E ] similarity_floor (retrieval miss): NOT EXERCISED: no vector retrieval results to inspect.
[PASS] latency (latency): run took 13.3s, within budget.
[PASS] cost (cost): run used 10248 tokens, within budget.

16/16 deterministic checks passed (11 on inspected evidence, 5 not exercised).
## exit code: 0
