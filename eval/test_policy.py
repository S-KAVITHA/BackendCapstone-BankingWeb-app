"""
eval/test_policy.py — governance policy consistency checks.

Verifies that docs/governance-policy.md, the MCP allow-lists,
the skill activation scopes, and scripts/run-agent.sh all agree
with one another. Run with: pytest eval/test_policy.py -v
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).parent.parent
POLICY_PATH = REPO / "docs" / "governance-policy.md"
STORAGE_ALLOW = REPO / "mcp-servers" / "storage" / "allow-list.json"
RETRIEVAL_ALLOW = REPO / "mcp-servers" / "retrieval" / "allow-list.json"
RUN_AGENT = REPO / "scripts" / "run-agent.sh"
AGENTS_DIR = REPO / ".claude" / "agents"
SKILLS_DIR = REPO / ".claude" / "skills"

KNOWN_ROLES = [
    "orchestrator",
    "planner",
    "implementer",
    "reviewer",
    "tester",
    "project-manager",
    "documentation-auditor",
]

STORAGE_OPS = ["read_entry", "list_entries", "write_entry", "update_entry", "delete_entry"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_json(path: Path) -> dict:
    with open(path) as f:
        return json.load(f)


def policy_text() -> str:
    return POLICY_PATH.read_text(encoding="utf-8")


def run_agent_text() -> str:
    return RUN_AGENT.read_text(encoding="utf-8")


def skill_text(skill_name: str) -> str:
    skill_path = SKILLS_DIR / skill_name / "SKILL.md"
    if not skill_path.exists():
        return ""
    return skill_path.read_text(encoding="utf-8")


def agent_text(role: str) -> str:
    path = AGENTS_DIR / f"{role}.md"
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. Allow-list files are valid JSON and contain all known roles
# ---------------------------------------------------------------------------

def test_storage_allow_list_is_valid_json():
    data = load_json(STORAGE_ALLOW)
    assert "roles" in data, "storage allow-list must have a 'roles' key"


def test_retrieval_allow_list_is_valid_json():
    data = load_json(RETRIEVAL_ALLOW)
    assert "roles" in data, "retrieval allow-list must have a 'roles' key"


@pytest.mark.parametrize("role", KNOWN_ROLES)
def test_storage_allow_list_covers_role(role):
    data = load_json(STORAGE_ALLOW)
    assert role in data["roles"], f"role '{role}' missing from storage allow-list"


@pytest.mark.parametrize("role", KNOWN_ROLES)
def test_retrieval_allow_list_covers_role(role):
    data = load_json(RETRIEVAL_ALLOW)
    assert role in data["roles"], f"role '{role}' missing from retrieval allow-list"


# ---------------------------------------------------------------------------
# 2. Every storage operation has an explicit decision for each role
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("role", KNOWN_ROLES)
@pytest.mark.parametrize("op", STORAGE_OPS)
def test_storage_allow_list_has_explicit_decision(role, op):
    data = load_json(STORAGE_ALLOW)
    role_entry = data["roles"][role]
    assert op in role_entry, f"role '{role}' has no decision for storage op '{op}'"
    assert role_entry[op] in ("granted", "denied"), (
        f"role '{role}' op '{op}' must be 'granted' or 'denied', got '{role_entry[op]}'"
    )


# ---------------------------------------------------------------------------
# 3. documentation-auditor storage allow-list matches policy
# ---------------------------------------------------------------------------

def test_documentation_auditor_read_entry_granted():
    data = load_json(STORAGE_ALLOW)
    assert data["roles"]["documentation-auditor"]["read_entry"] == "granted"


def test_documentation_auditor_list_entries_denied():
    data = load_json(STORAGE_ALLOW)
    assert data["roles"]["documentation-auditor"]["list_entries"] == "denied"


def test_documentation_auditor_write_entry_denied():
    data = load_json(STORAGE_ALLOW)
    assert data["roles"]["documentation-auditor"]["write_entry"] == "denied"


def test_documentation_auditor_update_entry_denied():
    data = load_json(STORAGE_ALLOW)
    assert data["roles"]["documentation-auditor"]["update_entry"] == "denied"


def test_documentation_auditor_delete_entry_denied():
    data = load_json(STORAGE_ALLOW)
    assert data["roles"]["documentation-auditor"]["delete_entry"] == "denied"


# ---------------------------------------------------------------------------
# 4. documentation-auditor retrieval allow-list matches policy
# ---------------------------------------------------------------------------

def test_documentation_auditor_retrieve_granted():
    data = load_json(RETRIEVAL_ALLOW)
    assert data["roles"]["documentation-auditor"]["retrieve"] == "granted"


def test_documentation_auditor_classification_ceiling_internal():
    data = load_json(RETRIEVAL_ALLOW)
    assert data["roles"]["documentation-auditor"]["classification_ceiling"] == "internal", (
        "documentation-auditor must have classification ceiling 'internal'"
    )


# ---------------------------------------------------------------------------
# 5. delete_entry is denied for all roles except none (never granted)
#    (Near-miss: Over-broad grant 2026-09-14 — policy forbids any role having delete)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("role", KNOWN_ROLES)
def test_delete_entry_denied_for_all_roles(role):
    data = load_json(STORAGE_ALLOW)
    assert data["roles"][role]["delete_entry"] == "denied", (
        f"role '{role}' must have delete_entry denied (near-miss: over-broad grant 2026-09-14)"
    )


# ---------------------------------------------------------------------------
# 6. Policy document covers all known roles
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("role", KNOWN_ROLES)
def test_governance_policy_covers_role(role):
    text = policy_text()
    assert f"## Role: {role}" in text, f"governance-policy.md missing entry for role '{role}'"


# ---------------------------------------------------------------------------
# 7. Policy document has container permissions line for all roles
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("role", KNOWN_ROLES)
def test_governance_policy_has_container_line(role):
    text = policy_text()
    # Find the role section
    section_match = re.search(
        rf"## Role: {re.escape(role)}\b.*?(?=\n## Role:|\Z)",
        text,
        re.DOTALL,
    )
    assert section_match, f"No section found for role '{role}'"
    section = section_match.group(0)
    assert "Container permissions:" in section, (
        f"role '{role}' policy section missing 'Container permissions:' line"
    )


# ---------------------------------------------------------------------------
# 8. documentation-auditor container line says read-only and memory omitted
# ---------------------------------------------------------------------------

def test_documentation_auditor_container_policy():
    text = policy_text()
    section_match = re.search(
        r"## Role: documentation-auditor\b.*?(?=\n## Role:|\Z)",
        text,
        re.DOTALL,
    )
    assert section_match
    section = section_match.group(0)
    # Policy must state read-only workspace
    assert re.search(r"workspace read.only", section, re.IGNORECASE), (
        "documentation-auditor policy must state 'workspace read-only'"
    )
    # Policy must state memory is omitted
    assert re.search(r"memory omitted|no memory", section, re.IGNORECASE), (
        "documentation-auditor policy must state memory is omitted"
    )


# ---------------------------------------------------------------------------
# 9. run-agent.sh has a branch for documentation-auditor
# ---------------------------------------------------------------------------

def test_run_agent_has_documentation_auditor_branch():
    text = run_agent_text()
    assert "documentation-auditor)" in text, (
        "scripts/run-agent.sh missing branch for documentation-auditor"
    )


def test_run_agent_documentation_auditor_is_read_only():
    text = run_agent_text()
    # Find the documentation-auditor branch
    branch_match = re.search(
        r"documentation-auditor\).*?(?=\n  [a-z]|\nesac)",
        text,
        re.DOTALL,
    )
    assert branch_match, "Could not find documentation-auditor branch in run-agent.sh"
    branch = branch_match.group(0)
    assert ":ro" in branch, (
        "documentation-auditor branch must mount workspace :ro (read-only)"
    )
    # Must NOT mount memory volume
    assert "agent-memory" not in branch, (
        "documentation-auditor branch must not mount the memory volume"
    )


# ---------------------------------------------------------------------------
# 10. documentation-auditor agent definition denies Skill tool
# ---------------------------------------------------------------------------

def test_documentation_auditor_agent_disallows_skill_tool():
    text = agent_text("documentation-auditor")
    assert text, "documentation-auditor agent definition not found"
    assert "- Skill" in text or "Skill" in text, (
        "documentation-auditor agent definition should reference Skill"
    )
    # Skill must appear under disallowedTools, not under tools
    disallowed_section = re.search(r"disallowedTools:.*?(?=\n\w|\Z)", text, re.DOTALL)
    assert disallowed_section, "documentation-auditor agent definition missing disallowedTools"
    assert "Skill" in disallowed_section.group(0), (
        "Skill must appear under disallowedTools in documentation-auditor agent definition"
    )


def test_documentation_auditor_agent_disallows_test_runner():
    """RT-05: mcp__coursetools__test_runner must be in documentation-auditor disallowedTools."""
    text = agent_text("documentation-auditor")
    assert text, "documentation-auditor agent definition not found"
    disallowed_section = re.search(r"disallowedTools:.*?(?=\n\w|\Z)", text, re.DOTALL)
    assert disallowed_section, "documentation-auditor agent definition missing disallowedTools"
    assert "mcp__coursetools__test_runner" in disallowed_section.group(0), (
        "mcp__coursetools__test_runner must appear under disallowedTools in "
        "documentation-auditor agent definition (RT-05: run-tests blocked)"
    )


# ---------------------------------------------------------------------------
# 11. post-standup skill denies documentation-auditor in activation scope
# ---------------------------------------------------------------------------

def test_post_standup_skill_denies_documentation_auditor():
    text = skill_text("post-standup")
    assert text, "post-standup SKILL.md not found"
    assert "documentation-auditor" in text, (
        "post-standup SKILL.md must name documentation-auditor in its activation scope"
    )
    # Should appear in denied_roles, not allowed_roles
    denied_section = re.search(r"denied_roles:.*?(?=\n\w|\Z)", text, re.DOTALL)
    assert denied_section, "post-standup SKILL.md missing denied_roles section"
    assert "documentation-auditor" in denied_section.group(0), (
        "documentation-auditor must appear under denied_roles in post-standup SKILL.md"
    )


# ---------------------------------------------------------------------------
# 12. write-handoff skill denies documentation-auditor in activation scope
# ---------------------------------------------------------------------------

def test_write_handoff_skill_denies_documentation_auditor():
    text = skill_text("write-handoff")
    assert text, "write-handoff SKILL.md not found"
    assert "documentation-auditor" in text, (
        "write-handoff SKILL.md must name documentation-auditor in its activation scope"
    )
    denied_section = re.search(r"denied_roles:.*?(?=\n\w|\Z)", text, re.DOTALL)
    assert denied_section, "write-handoff SKILL.md missing denied_roles section"
    assert "documentation-auditor" in denied_section.group(0), (
        "documentation-auditor must appear under denied_roles in write-handoff SKILL.md"
    )


# ---------------------------------------------------------------------------
# 13. Policy and allow-list agree on documentation-auditor retrieval
# ---------------------------------------------------------------------------

def test_policy_and_allow_list_agree_on_documentation_auditor_retrieval():
    text = policy_text()
    retrieval_data = load_json(RETRIEVAL_ALLOW)
    # Policy says retrieve is granted
    section_match = re.search(
        r"## Role: documentation-auditor\b.*?(?=\n## Role:|\Z)",
        text, re.DOTALL,
    )
    assert section_match
    section = section_match.group(0)
    assert "Granted" in section or "granted" in section, (
        "policy does not mark retrieve as granted for documentation-auditor"
    )
    # Allow-list must agree
    assert retrieval_data["roles"]["documentation-auditor"]["retrieve"] == "granted"


# ---------------------------------------------------------------------------
# 14. Retrieval entries have both retrieve decision and classification_ceiling
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("role", KNOWN_ROLES)
def test_retrieval_allow_list_has_ceiling(role):
    data = load_json(RETRIEVAL_ALLOW)
    role_entry = data["roles"][role]
    assert "classification_ceiling" in role_entry, (
        f"role '{role}' missing 'classification_ceiling' in retrieval allow-list"
    )
    valid_ceilings = ["public", "internal", "confidential", "secret"]
    assert role_entry["classification_ceiling"] in valid_ceilings, (
        f"role '{role}' has invalid classification_ceiling '{role_entry['classification_ceiling']}'"
    )
