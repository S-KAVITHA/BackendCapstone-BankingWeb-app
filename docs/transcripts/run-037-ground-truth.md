## Run 037: proj-lessons ground truth, all four scenario types (Q11 defined before this run)
## date: 2026-12-05T00:58:04Z  commit: 9f73f71
## corpus: /tmp/lessons-corpus = .memory/reference/lesson-*.md + test-fixtures/retrieval/lesson-datasource-credentials.md
/usr/local/lib/python3.14/dist-packages/fastmcp/server/auth/providers/jwt.py:10: AuthlibDeprecationWarning: authlib.jose module is deprecated, please use joserfc instead.
It will be compatible before version 2.0.0.
  from authlib.jose import JsonWebKey, JsonWebToken
Q1: PASS "What should I check before moving money between two accounts?" [lesson-transfer-validate-target-first.md#chunk0(internal,keyword,None), lesson-transfer-validate-target-first.md#chunk1(internal,keyword,None), lesson-agent-frontmatter-and-tool-ids.md#chunk1(internal,keyword,None)]
Q2: PASS "How should new backend code write log messages?" [lesson-slf4j-not-println.md#chunk0(internal,keyword,None), lesson-slf4j-not-println.md#chunk2(internal,keyword,None), lesson-knowledge-readonly-mount.md#chunk1(internal,keyword,None)]
Q3: PASS "Why can't chmod make the knowledge folder read-only for the agent?" [lesson-knowledge-readonly-mount.md#chunk0(internal,vector,0.705)]
Q4: PASS "The coursetools MCP server fails with connection closed. Which Python package version do I need?" [lesson-pin-mcp-sdk-v1.md#chunk0(internal,vector,0.754)]
Q5: PASS "How do I make sure an agent's granted tool names actually exist on the server?" [lesson-agent-frontmatter-and-tool-ids.md#chunk1(internal,vector,0.669)]
Q6: PASS "What should the agent do when a memory entry has no review date?" [lesson-stale-memory-review-dates.md#chunk1(internal,vector,0.857)]
Q7: PASS "Where are the database username and password configured?" [lesson-pin-mcp-sdk-v1.md#chunk0(internal,keyword,None), lesson-knowledge-readonly-mount.md#chunk0(internal,keyword,None), lesson-slf4j-not-println.md#chunk2(internal,keyword,None)]
Q8: PASS (rejected) ToolError: Error calling tool 'retrieve': classification_ceiling 'confidential' exceeds the server maximum 'internal' (RETRIEVAL_MAX_CEILING). Request denied.
Q9: PASS "In print mode, the agent says it is not allowed to use a tool that is already listed in its frontmatter. What do I need to pass on the command line?" [lesson-claude-print-mode-grants.md#chunk0(public,keyword,None), lesson-claude-print-mode-grants.md#chunk1(public,keyword,None), lesson-knowledge-readonly-mount.md#chunk1(internal,keyword,None)]
Q10: PASS "A memory decision is past its review-by date. Should the agent still apply it?" [lesson-stale-memory-review-dates.md#chunk1(internal,vector,0.732)]
Q11: PASS "What does this error mean: Input must be provided either through stdin or as a prompt argument" [lesson-claude-print-mode-grants.md#chunk0(public,keyword,None), lesson-transfer-validate-target-first.md#chunk1(internal,keyword,None), lesson-agent-frontmatter-and-tool-ids.md#chunk0(internal,keyword,None)]

11/11 passed
