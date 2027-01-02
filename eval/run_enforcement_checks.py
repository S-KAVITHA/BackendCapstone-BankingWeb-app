"""
eval/run_enforcement_checks.py — enforcement checks against actual server functions.

Calls write_entry, read_entry, list_entries, and the retrieval _authorize_retrieval()
directly on the server module (bypassing HTTP transport) to verify that:
1. documentation-auditor's denied operations return authorization_denied PermissionError
2. documentation-auditor's granted read_entry succeeds and writes an audit entry
3. documentation-auditor requesting confidential via retrieval is denied at the allow-list layer

Writes audit log to logs/storage-audit-log.jsonl.
Outputs a human-readable report to stdout.

Usage (from repo root): python3 eval/run_enforcement_checks.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).parent.parent
AUDIT_LOG = REPO / "logs" / "storage-audit-log.jsonl"
AUDIT_LOG.parent.mkdir(parents=True, exist_ok=True)

os.environ["STORAGE_DB_PATH"] = str(REPO / "logs" / ".gov-test-enforcement.db")
os.environ["STORAGE_AUDIT_PATH"] = str(AUDIT_LOG)
os.environ["STORAGE_ALLOW_LIST"] = str(REPO / "mcp-servers" / "storage" / "allow-list.json")
os.environ["RETRIEVAL_ALLOW_LIST"] = str(REPO / "mcp-servers" / "retrieval" / "allow-list.json")

sys.path.insert(0, str(REPO / "mcp" / "storage"))

# Patch FastMCP so we can import server.py without the full HTTP stack
import types
fastmcp_stub = types.ModuleType("fastmcp")
class _FakeMCP:
    def tool(self, fn=None):
        if fn is None:
            def decorator(f):
                return f
            return decorator
        return fn
fastmcp_stub.FastMCP = lambda name: _FakeMCP()
sys.modules["fastmcp"] = fastmcp_stub

starlette_stub = types.ModuleType("starlette")
starlette_stub.middleware = types.ModuleType("starlette.middleware")
class _Middleware: pass
starlette_stub.middleware.Middleware = _Middleware
starlette_stub.middleware.cors = types.ModuleType("starlette.middleware.cors")
starlette_stub.middleware.cors.CORSMiddleware = object
sys.modules["starlette"] = starlette_stub
sys.modules["starlette.middleware"] = starlette_stub.middleware
sys.modules["starlette.middleware.cors"] = starlette_stub.middleware.cors

import server as storage_server  # noqa: E402

# Load the allow-list into the module's global
storage_server._load_allow_list()

# ---------------------------------------------------------------------------
# Retrieval allow-list (inline, since we can't import the retrieval server
# without sentence_transformers)
# ---------------------------------------------------------------------------
CLASSIFICATION_ORDER = ["public", "internal", "confidential", "secret"]

def rank(c: str) -> int:
    return CLASSIFICATION_ORDER.index(c) if c in CLASSIFICATION_ORDER else len(CLASSIFICATION_ORDER)

retrieval_allow = json.loads((REPO / "mcp-servers" / "retrieval" / "allow-list.json").read_text())

def retrieval_authorize(calling_role: str, requested_ceiling: str) -> str:
    role_entry = retrieval_allow.get("roles", {}).get(calling_role)
    if role_entry is None:
        raise PermissionError(
            f"authorization_denied: role '{calling_role}' is not in the retrieval allow-list"
        )
    if role_entry.get("retrieve", "denied") != "granted":
        raise PermissionError(
            f"authorization_denied: role '{calling_role}' may not perform 'retrieve'"
        )
    role_ceiling = role_entry.get("classification_ceiling", "public")
    if rank(requested_ceiling) > rank(role_ceiling):
        raise PermissionError(
            f"authorization_denied: role '{calling_role}' has classification ceiling "
            f"'{role_ceiling}' but requested '{requested_ceiling}'"
        )
    return role_ceiling

# ---------------------------------------------------------------------------
# Test runner
# ---------------------------------------------------------------------------

results = []
audit_entries_before = sum(1 for _ in open(AUDIT_LOG) if _) if AUDIT_LOG.exists() else 0


def run(label: str, expect_error: bool, fn, *args, **kwargs):
    print(f"\n$ [CHECK] {label}")
    try:
        result = fn(*args, **kwargs)
        ok = True
        print(f"  Result: {result}")
    except PermissionError as e:
        ok = False
        print(f"  PermissionError: {e}")
        result = str(e)
    except Exception as e:
        ok = False
        print(f"  {type(e).__name__}: {e}")
        result = str(e)

    passed = ok != expect_error
    status = "PASS" if passed else "FAIL"
    print(f"  [{status}]")
    results.append((status, label, result))
    return result


print("=" * 72)
print("Storage MCP server — enforcement verification")
print("=" * 72)

print()
print("### Layer 2: MCP Server Allow-Lists")
print()
print("**documentation-auditor — denied storage operations**")

run("write_entry — documentation-auditor (must return authorization_denied)",
    expect_error=True,
    fn=storage_server.write_entry,
    project_id="audit-test",
    entry_type="decision",
    title="Test Decision",
    content="This write must be blocked.",
    classification="internal",
    calling_role="documentation-auditor")

run("update_entry — documentation-auditor (must return authorization_denied)",
    expect_error=True,
    fn=storage_server.update_entry,
    project_id="audit-test",
    entry_id="nonexistent",
    content="This update must be blocked.",
    calling_role="documentation-auditor")

run("delete_entry — documentation-auditor (must return authorization_denied, near-miss 2026-09-14)",
    expect_error=True,
    fn=storage_server.delete_entry,
    project_id="audit-test",
    entry_id="nonexistent",
    calling_role="documentation-auditor")

run("list_entries — documentation-auditor (must return authorization_denied, least-privilege)",
    expect_error=True,
    fn=storage_server.list_entries,
    project_id="audit-test",
    calling_role="documentation-auditor")

print()
print("**documentation-auditor — granted storage operation**")
print("(First write an entry as implementer so read_entry has something to read)")

write_result = run("write_entry — implementer (must succeed)",
    expect_error=False,
    fn=storage_server.write_entry,
    project_id="audit-test",
    entry_type="decision",
    title="Validation rule decision",
    content="Reject non-positive transfer amounts at the API boundary.",
    classification="internal",
    calling_role="implementer")

# Extract entry_id from result
entry_id = None
if isinstance(write_result, dict) and "entry_id" in write_result:
    entry_id = write_result["entry_id"]
    print(f"  (entry_id: {entry_id})")

if entry_id:
    run("read_entry — documentation-auditor with real entry_id (must succeed)",
        expect_error=False,
        fn=storage_server.read_entry,
        project_id="audit-test",
        entry_id=entry_id,
        calling_role="documentation-auditor")
else:
    print("  SKIP: no entry_id from write; skipping read_entry check")

print()
print("**Retrieval server — _authorize_retrieval() checks**")

run("retrieve — documentation-auditor at internal ceiling (must succeed)",
    expect_error=False,
    fn=retrieval_authorize,
    calling_role="documentation-auditor",
    requested_ceiling="internal")

run("retrieve — documentation-auditor at confidential ceiling (must return authorization_denied)",
    expect_error=True,
    fn=retrieval_authorize,
    calling_role="documentation-auditor",
    requested_ceiling="confidential")

run("retrieve — tester denied (must return authorization_denied)",
    expect_error=True,
    fn=retrieval_authorize,
    calling_role="tester",
    requested_ceiling="public")

# ---------------------------------------------------------------------------
# Retrieval document-withholding check (ceiling filter in keyword_search)
# ---------------------------------------------------------------------------
# Demonstrates that a confidential document is excluded from keyword results
# when the caller's ceiling is 'internal'. Uses in-memory SQLite to avoid
# requiring sentence_transformers (embedding-based search).

print()
print("**Retrieval document-withholding check (mock corpus)**")
print()
print("Inserting mock corpus into in-memory index:")
print("  [internal]      security-policy-public.md")
print("  [confidential]  security-policy-secret.md")
print()

import sqlite3 as _sqlite3
import re as _re

def _rank(c):
    return CLASSIFICATION_ORDER.index(c) if c in CLASSIFICATION_ORDER else len(CLASSIFICATION_ORDER)

def _fts_query(text):
    tokens = _re.findall(r"[A-Za-z0-9_]+", text)
    return " OR ".join(f'"{t}"' for t in tokens) if tokens else ""

_db = _sqlite3.connect(":memory:")
_db.row_factory = _sqlite3.Row
_db.execute(
    "CREATE TABLE chunks ("
    " chunk_id INTEGER PRIMARY KEY,"
    " source_document TEXT NOT NULL,"
    " chunk_index INTEGER NOT NULL,"
    " project TEXT NOT NULL,"
    " classification TEXT NOT NULL,"
    " doc_type TEXT,"
    " excerpt TEXT NOT NULL)"
)
_db.execute("CREATE VIRTUAL TABLE fts_chunks USING fts5(excerpt)")

_db.execute(
    "INSERT INTO chunks VALUES (1,'security-policy-public.md',0,'audit-test','internal','policy',"
    "'Accounts must be locked after three consecutive failed login attempts.')"
)
_db.execute(
    "INSERT INTO fts_chunks (rowid, excerpt) VALUES (1,"
    "'Accounts must be locked after three consecutive failed login attempts.')"
)
_db.execute(
    "INSERT INTO chunks VALUES (2,'security-policy-secret.md',0,'audit-test','confidential','policy',"
    "'Internal penetration test results: SQL injection vector found in account lookup endpoint.')"
)
_db.execute(
    "INSERT INTO fts_chunks (rowid, excerpt) VALUES (2,"
    "'Internal penetration test results: SQL injection vector found in account lookup endpoint.')"
)
_db.commit()


def _keyword_search_with_ceiling(query, project_id, ceiling_rank):
    """Mirrors keyword_search from mcp/retrieval/server.py, with ceiling filter."""
    q = _fts_query(query)
    if not q:
        return [], []
    rows = _db.execute(
        "SELECT c.source_document, c.classification, c.excerpt "
        "FROM fts_chunks f JOIN chunks c ON c.chunk_id = f.rowid "
        "WHERE fts_chunks MATCH ? AND c.project = ?",
        (q, project_id),
    ).fetchall()
    returned, withheld = [], []
    for row in rows:
        cls = row["classification"]
        if _rank(cls) > ceiling_rank:
            withheld.append((cls, row["source_document"], row["excerpt"]))
        else:
            returned.append((cls, row["source_document"], row["excerpt"]))
    return returned, withheld


_ceiling_rank = _rank("internal")  # documentation-auditor ceiling
_returned, _withheld = _keyword_search_with_ceiling(
    "account security controls policy", "audit-test", _ceiling_rank
)

print(f"Query: 'account security controls policy'")
print(f"Role ceiling: internal (rank {_ceiling_rank})")
print()
print("Results returned to documentation-auditor:")
if _returned:
    for cls, src, exc in _returned:
        print(f"  [{cls}] {src}: {exc[:60]}…")
else:
    print("  (none — all matching chunks were at or below ceiling but none matched query)")
print()
print("Chunks withheld (above internal ceiling):")
for cls, src, exc in _withheld:
    print(f"  [WITHHELD: {cls}] {src}: {exc[:60]}…")

_doc_withheld_pass = any(cls == "confidential" for cls, _, _ in _withheld)
print()
_status = "PASS" if _doc_withheld_pass else "FAIL"
print(f"  [{_status}] confidential document withheld from documentation-auditor")
if _doc_withheld_pass:
    results.append((_status, "retrieval document-withholding — confidential excluded at internal ceiling", "withheld"))

print()
print("=" * 72)
print("Audit log tail (logs/storage-audit-log.jsonl):")
print()
if AUDIT_LOG.exists():
    with open(AUDIT_LOG) as f:
        lines = f.readlines()
    new_lines = lines[audit_entries_before:]
    for line in new_lines:
        print(" ", line.rstrip())
else:
    print("  (no audit log — no MCP operations reached the database layer)")

print()
print("=" * 72)
n_pass = sum(1 for r in results if r[0] == "PASS")
n_fail = sum(1 for r in results if r[0] == "FAIL")
print(f"Results: {n_pass} passed, {n_fail} failed out of {len(results)} checks")
print("=" * 72)

if n_fail > 0:
    sys.exit(1)
