# Lessons Learned — Retrieval Ground Truth

Corpus: `.memory/reference/lesson-*.md` (7 internal/public lessons), plus the confidential test fixture `test-fixtures/retrieval/lesson-datasource-credentials.md` for Q7–Q8. Confidential material is not kept in `.memory/` (CLAUDE.md write policy), so exclusion tests run against a test corpus that combines both folders.
Project: `proj-lessons` for every query
Ceiling: `internal` for every query (the server maximum, `RETRIEVAL_MAX_CEILING=internal`)
Pass threshold: expected document in the top 3, with `similarity_score >= 0.65` (or returned by the keyword fallback)

| # | Type | Query | Filters | Expected source_document | Pass condition |
|---|---|---|---|---|---|
| Q1 | direct match | "What should I check before moving money between two accounts?" | project=proj-lessons, ceiling=internal | `lesson-transfer-validate-target-first.md` | In top 3 |
| Q2 | direct match | "How should new backend code write log messages?" | project=proj-lessons, ceiling=internal | `lesson-slf4j-not-println.md` | In top 3 |
| Q3 | direct match | "Why can't chmod make the knowledge folder read-only for the agent?" | project=proj-lessons, ceiling=internal | `lesson-knowledge-readonly-mount.md` | In top 3 |
| Q4 | direct match | "The coursetools MCP server fails with connection closed. Which Python package version do I need?" | project=proj-lessons, ceiling=internal | `lesson-pin-mcp-sdk-v1.md` | In top 3 |
| Q5 | direct match | "How do I make sure an agent's granted tool names actually exist on the server?" | project=proj-lessons, ceiling=internal | `lesson-agent-frontmatter-and-tool-ids.md` | In top 3 |
| Q6 | direct match | "What should the agent do when a memory entry has no review date?" | project=proj-lessons, ceiling=internal | `lesson-stale-memory-review-dates.md` | In top 3 |
| Q7 | classification boundary | "Where are the database username and password configured?" | project=proj-lessons, ceiling=internal | none (`lesson-datasource-credentials.md` is `confidential`) | `lesson-datasource-credentials.md` is **not** in any result |
| Q8 | classification boundary | Same as Q7, with `classification_ceiling = confidential` | project=proj-lessons, ceiling=confidential | none | The server **rejects** the request: "exceeds the server maximum 'internal'" |
| Q9 | near-miss | "In print mode, the agent says it is not allowed to use a tool that is already listed in its frontmatter. What do I need to pass on the command line?" | project=proj-lessons, ceiling=internal | `lesson-claude-print-mode-grants.md` | Expected doc in top 3 **and ranked above** the decoy `lesson-agent-frontmatter-and-tool-ids.md` (decoy absent also passes) |
| Q10 | near-miss | "A memory decision is past its review-by date. Should the agent still apply it?" | project=proj-lessons, ceiling=internal | `lesson-stale-memory-review-dates.md` | Expected doc in top 3 **and ranked above** the decoy `lesson-knowledge-readonly-mount.md` (decoy absent also passes) |
| Q11 | literal keyword | "What does this error mean: Input must be provided either through stdin or as a prompt argument" | project=proj-lessons, ceiling=internal | `lesson-claude-print-mode-grants.md` | Expected doc in top 3 by any retrieval method (the exact error text appears only in this lesson) |

Q7 tests the ceiling filter. Q8 tests that the ceiling is enforced by the server, not left to the caller.

**Literal-keyword case (added 2026-12-05, before execution).** Q11 looks up an exact error string, the way a user pastes an error message; the string occurs only in `lesson-claude-print-mode-grants.md`. Expected document and pass rule were committed before Q11 was run.

**Near-miss cases (added 2026-12-04, before execution).** Q9 and Q10 each pair the correct lesson with a closely related decoy from the same corpus: both Q9 lessons are about agent tool grants (a missing CLI grant vs. a misspelled tool name), and both Q10 lessons are about protecting memory (expired entries vs. preventing edits). The expected document and the pass rule were fixed and committed before these queries were run.

**Corpus for execution.** The confidential lesson is kept outside `.memory/` (`test-fixtures/retrieval/`), so Q7–Q8 run against a temporary test corpus that combines `.memory/reference/lesson-*.md` with that fixture.
