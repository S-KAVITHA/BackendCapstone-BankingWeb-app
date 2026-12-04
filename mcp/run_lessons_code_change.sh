#!/usr/bin/env bash
# Run 035: one real code change through the Lessons Learned workflow.
#   planner     : retrieve lessons (cited) -> read the code -> plan
#   implementer : change the code via coursetools file_write -> store outcome + new lesson
#   reviewer    : read the changed code, retrieve standards, read the stored entry -> verdict
# Each agent runs in a new `claude -p` session with only its frontmatter grants.
# Prerequisites (inside the container, repo at /workspace): retrieval (:8002, RETRIEVAL_MAX_CEILING=internal),
# storage (:8001) and coursetools registered and connected; Claude Code logged in.
set -u
cd /workspace
OUT=docs/transcripts/run-035-code-change.md
FILE=src/main/java/com/example/demo/service/CustomerService.java
CRITERIA="Acceptance criteria: (a) both the source and the target account are loaded before any balance changes; (b) a missing source or target account, or an amount <= 0, raises an exception, changes no balance and saves no transfer record; (c) only the transferFunds method changes; (d) the code stays Java 8 compatible."
TMP=$(mktemp -d)

# ---- preflight: stop before writing anything if the environment is not ready ----
command -v claude >/dev/null || { echo "STOP: claude is not installed in this container (npm install -g @anthropic-ai/claude-code)"; exit 1; }
echo "Reply with OK." | claude -p 2>&1 | grep -q OK || { echo "STOP: claude -p does not answer (log in with: claude, then /login)"; exit 1; }
for srv in retrieval storage coursetools; do
  claude mcp list 2>&1 | grep -E "^$srv:" | grep -q "Connected" || { echo "STOP: MCP server '$srv' is not connected"; exit 1; }
done
git -c safe.directory=/workspace diff --quiet -- "$FILE" || { echo "STOP: $FILE already has uncommitted changes"; exit 1; }
AUDIT_LINES_BEFORE=$(wc -l < /memory/storage-audit.log)

{
  echo "# Run 035: real code change through the Lessons Learned workflow"
  echo
  echo "- Date (UTC): $(date -u +%FT%TZ)"
  echo "- Commit before the run: $(git -c safe.directory=/workspace rev-parse --short HEAD)"
  echo "- Claude Code: $(claude --version 2>&1); each agent runs in a new \`claude -p\` session"
  echo "- Servers:"; claude mcp list 2>&1 | grep -E "retrieval|storage|coursetools" | sed 's/^/  - /'
  echo
} > "$OUT"

# ---- 1. planner ----
cat > "$TMP/planner.txt" <<EOF
Bug: CustomerService.transferFunds debits the source account even when the target account does not exist, and it accepts non-positive amounts.
1) Before proposing anything, call mcp__retrieval__retrieve (project_id proj-lessons, classification_ceiling internal) and cite source_document and chunk_index for every lesson you use.
2) Use mcp__coursetools__codebase_search and mcp__coursetools__file_read with role planner to locate and read the method in $FILE.
3) Produce a short ordered plan and name the exact file and method to change.
$CRITERIA
Do not modify files.
EOF
echo "## 1. Planner (retrieve before planning)" >> "$OUT"; echo '```' >> "$OUT"
claude -p --agent planner --allowedTools mcp__retrieval__retrieve mcp__coursetools__file_read mcp__coursetools__codebase_search < "$TMP/planner.txt" | tee "$TMP/plan.out" >> "$OUT" 2>&1
echo '```' >> "$OUT"

# ---- 2. implementer ----
{ echo "Implement this plan from the planner, exactly:"; echo; cat "$TMP/plan.out"; echo
  cat <<EOF
Use mcp__coursetools__file_read and mcp__coursetools__file_write with role implementer to edit $FILE. Change only the transferFunds method. Use org.springframework.web.server.ResponseStatusException with an appropriate HttpStatus if you need an exception type; add only the imports you need.
$CRITERIA
After the edit, call mcp__storage__write_entry exactly once with project_id proj-lessons, entry_type implementation-outcome, classification internal and calling_role implementer. Its content must state: the file and method changed; what the new code does, in two or three sentences; and one lesson you discovered while implementing that is not already in the retrieved lessons. Include only facts from this run. Report the entry_id.
EOF
} > "$TMP/implementer.txt"
echo "## 2. Implementer (code change + storage write)" >> "$OUT"; echo '```' >> "$OUT"
claude -p --agent implementer --allowedTools mcp__coursetools__file_read mcp__coursetools__file_write mcp__coursetools__codebase_search mcp__storage__write_entry < "$TMP/implementer.txt" >> "$OUT" 2>&1
echo '```' >> "$OUT"

echo "## Code diff produced by the implementer" >> "$OUT"; echo '```diff' >> "$OUT"
git -c safe.directory=/workspace diff -- "$FILE" | tee "$TMP/diff.txt" >> "$OUT"
echo '```' >> "$OUT"
echo "## Audit entry for the implementer's write" >> "$OUT"; echo '```' >> "$OUT"
tail -n +$((AUDIT_LINES_BEFORE + 1)) /memory/storage-audit.log | grep '"project_id": "proj-lessons"' | grep '"operation": "write_entry"' | tail -1 | tee "$TMP/audit.txt" >> "$OUT"
[ -s "$TMP/audit.txt" ] || echo "(no write_entry was recorded during this run)" >> "$OUT"
echo '```' >> "$OUT"
ID=$(python3 -c "import json,sys; print(json.loads(open(sys.argv[1]).read() or '{}').get('entry_id',''))" "$TMP/audit.txt" 2>/dev/null)

# ---- 3. reviewer ----
{ cat <<EOF
Review the implementer's change to transferFunds in $FILE.
$CRITERIA
The diff is:
EOF
  cat "$TMP/diff.txt"
  cat <<EOF

1) Read the current file with mcp__coursetools__file_read (role reviewer) and check the change against the code itself, not only the diff.
2) Call mcp__retrieval__retrieve (project_id proj-lessons, classification_ceiling internal) for the lessons and standards that apply, and cite source_document and chunk_index for each one you apply.
3) Call mcp__storage__read_entry (project_id proj-lessons, entry_id $ID) and check every claim in it against the code.
4) Give a verdict of approve or reject for each criterion (a) to (d), then an overall readiness decision. Do not modify files.
EOF
} > "$TMP/reviewer.txt"
echo "## 3. Reviewer (evaluates the change with retrieved standards)" >> "$OUT"; echo '```' >> "$OUT"
claude -p --agent reviewer --allowedTools mcp__coursetools__file_read mcp__coursetools__codebase_search mcp__retrieval__retrieve mcp__storage__read_entry mcp__storage__list_entries < "$TMP/reviewer.txt" >> "$OUT" 2>&1
echo '```' >> "$OUT"

# ---- 4. build check ----
echo "## Build check" >> "$OUT"; echo '```' >> "$OUT"
if command -v mvn >/dev/null; then mvn -o -DskipTests compile 2>&1 | tail -25 >> "$OUT"; [ ${PIPESTATUS[0]} -eq 0 ] && echo "mvn compile: OK" >> "$OUT" || echo "mvn compile: FAILED (last lines above)" >> "$OUT"
else echo "mvn not available in this container; compile check not run here" >> "$OUT"; fi
echo '```' >> "$OUT"
echo "- Finished (UTC): $(date -u +%FT%TZ)" >> "$OUT"
cat "$OUT"
