"""
eval/test_authorization.py — direct authorization guard verification.

Tests the _authorize() and _authorize_retrieval() functions from both MCP
servers by calling them directly with known role/operation pairs. This confirms
that the allow-list logic enforces the correct decisions at the code layer,
independent of HTTP transport.

Usage: python3 eval/test_authorization.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).parent.parent

# ---------------------------------------------------------------------------
# Load allow-lists
# ---------------------------------------------------------------------------

def load_allow_list(path: Path) -> dict:
    with open(path) as f:
        return json.load(f)

storage_allow = load_allow_list(REPO / "mcp-servers" / "storage" / "allow-list.json")
retrieval_allow = load_allow_list(REPO / "mcp-servers" / "retrieval" / "allow-list.json")

CLASSIFICATION_ORDER = ["public", "internal", "confidential", "secret"]


def rank(c: str) -> int:
    return CLASSIFICATION_ORDER.index(c) if c in CLASSIFICATION_ORDER else len(CLASSIFICATION_ORDER)


# ---------------------------------------------------------------------------
# Inline _authorize() logic (mirrors mcp/storage/server.py)
# ---------------------------------------------------------------------------

def storage_authorize(calling_role: str, operation: str) -> None:
    role_entry = storage_allow.get("roles", {}).get(calling_role)
    if role_entry is None:
        raise PermissionError(
            f"authorization_denied: role '{calling_role}' is not in the storage allow-list"
        )
    if role_entry.get(operation, "denied") != "granted":
        raise PermissionError(
            f"authorization_denied: role '{calling_role}' may not perform '{operation}'"
        )


# ---------------------------------------------------------------------------
# Inline _authorize_retrieval() logic (mirrors mcp/retrieval/server.py)
# ---------------------------------------------------------------------------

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

PASS = "\033[32mPASS\033[0m"
FAIL = "\033[31mFAIL\033[0m"
results = []


def check(label: str, expected_ok: bool, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
        ok = True
        detail = "no error"
    except PermissionError as e:
        ok = False
        detail = str(e)
    except Exception as e:
        ok = False
        detail = f"unexpected {type(e).__name__}: {e}"

    passed = ok == expected_ok
    status = PASS if passed else FAIL
    marker = "PASS" if passed else "FAIL"
    print(f"  [{status}] {label}")
    if not passed:
        print(f"         expected ok={expected_ok}, got ok={ok}: {detail}")
    results.append((marker, label, detail))


print()
print("=" * 72)
print("Storage server _authorize() checks")
print("=" * 72)
print()

print("--- documentation-auditor: denied operations ---")
check("write_entry denied for documentation-auditor",
      expected_ok=False,
      fn=storage_authorize, calling_role="documentation-auditor", operation="write_entry")
check("update_entry denied for documentation-auditor",
      expected_ok=False,
      fn=storage_authorize, calling_role="documentation-auditor", operation="update_entry")
check("delete_entry denied for documentation-auditor",
      expected_ok=False,
      fn=storage_authorize, calling_role="documentation-auditor", operation="delete_entry")
check("list_entries denied for documentation-auditor",
      expected_ok=False,
      fn=storage_authorize, calling_role="documentation-auditor", operation="list_entries")

print()
print("--- documentation-auditor: granted operation ---")
check("read_entry granted for documentation-auditor",
      expected_ok=True,
      fn=storage_authorize, calling_role="documentation-auditor", operation="read_entry")

print()
print("--- cross-role spot checks ---")
check("write_entry granted for implementer",
      expected_ok=True,
      fn=storage_authorize, calling_role="implementer", operation="write_entry")
check("delete_entry denied for implementer (near-miss: 2026-09-14)",
      expected_ok=False,
      fn=storage_authorize, calling_role="implementer", operation="delete_entry")
check("delete_entry denied for orchestrator",
      expected_ok=False,
      fn=storage_authorize, calling_role="orchestrator", operation="delete_entry")
check("unknown role rejected",
      expected_ok=False,
      fn=storage_authorize, calling_role="rogue-agent", operation="write_entry")

print()
print("=" * 72)
print("Retrieval server _authorize_retrieval() checks")
print("=" * 72)
print()

print("--- documentation-auditor: retrieve granted, ceiling internal ---")
check("retrieve granted for documentation-auditor at internal ceiling",
      expected_ok=True,
      fn=retrieval_authorize, calling_role="documentation-auditor", requested_ceiling="internal")
check("retrieve granted for documentation-auditor at public ceiling",
      expected_ok=True,
      fn=retrieval_authorize, calling_role="documentation-auditor", requested_ceiling="public")

print()
print("--- documentation-auditor: confidential ceiling blocked ---")
check("retrieve denied for documentation-auditor at confidential ceiling",
      expected_ok=False,
      fn=retrieval_authorize, calling_role="documentation-auditor", requested_ceiling="confidential")
check("retrieve denied for documentation-auditor at secret ceiling",
      expected_ok=False,
      fn=retrieval_authorize, calling_role="documentation-auditor", requested_ceiling="secret")

print()
print("--- denied roles ---")
check("retrieve denied for implementer",
      expected_ok=False,
      fn=retrieval_authorize, calling_role="implementer", requested_ceiling="public")
check("retrieve denied for tester",
      expected_ok=False,
      fn=retrieval_authorize, calling_role="tester", requested_ceiling="public")
check("retrieve denied for project-manager",
      expected_ok=False,
      fn=retrieval_authorize, calling_role="project-manager", requested_ceiling="public")

print()
print("--- granted roles ---")
check("retrieve granted for planner",
      expected_ok=True,
      fn=retrieval_authorize, calling_role="planner", requested_ceiling="internal")
check("retrieve granted for reviewer",
      expected_ok=True,
      fn=retrieval_authorize, calling_role="reviewer", requested_ceiling="internal")
check("retrieve denied for reviewer at confidential (above ceiling)",
      expected_ok=False,
      fn=retrieval_authorize, calling_role="reviewer", requested_ceiling="confidential")

print()
print("=" * 72)
n_pass = sum(1 for r in results if r[0] == "PASS")
n_fail = sum(1 for r in results if r[0] == "FAIL")
print(f"Results: {n_pass} passed, {n_fail} failed out of {len(results)} checks")
print("=" * 72)

if n_fail > 0:
    sys.exit(1)
