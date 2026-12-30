#!/usr/bin/env bash
# Launch a role in its governed container environment.
#
# Usage: bash scripts/run-agent.sh <role> [extra claude args...]
#
# Default (no matching role): workspace read-only, no memory volume.
# This deny-first ordering means a role added to the orchestration but not
# yet added here gets the safest possible setting, not broad access.
set -euo pipefail

ROLE="${1:?Usage: run-agent.sh <role> [extra args]}"
shift

# Resolve workspace root (directory containing this script's parent)
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

case "$ROLE" in

  orchestrator)
    # Needs to read and write entries; coordinates the full pipeline.
    # Memory: mounted read-write so it can track cross-role workflow state.
    exec docker run --rm -it \
      -v "${REPO_ROOT}:/workspace:rw" \
      -v "agent-memory:/memory:rw" \
      -e "STORAGE_AUDIT_PATH=/memory/storage-audit.log" \
      -e "STORAGE_ALLOW_LIST=/workspace/mcp-servers/storage/allow-list.json" \
      -e "RETRIEVAL_ALLOW_LIST=/workspace/mcp-servers/retrieval/allow-list.json" \
      --name "agent-${ROLE}-$$" \
      claude-agent-base \
      claude -p "You are the orchestrator." "$@"
    ;;

  planner)
    # Reads entries and retrieves reference docs to build a plan. Never writes.
    # Memory: mounted read-only (needs reference corpus, not workflow state writes).
    exec docker run --rm -it \
      -v "${REPO_ROOT}:/workspace:ro" \
      -v "agent-memory:/memory:ro" \
      -e "STORAGE_AUDIT_PATH=/memory/storage-audit.log" \
      -e "STORAGE_ALLOW_LIST=/workspace/mcp-servers/storage/allow-list.json" \
      -e "RETRIEVAL_ALLOW_LIST=/workspace/mcp-servers/retrieval/allow-list.json" \
      --name "agent-${ROLE}-$$" \
      claude-agent-base \
      claude -p "You are the planner." "$@"
    ;;

  implementer)
    # Writes entries (decision records) and reads reference code. Never deletes.
    # Memory: mounted read-write so write_entry audit log can be appended.
    exec docker run --rm -it \
      -v "${REPO_ROOT}:/workspace:rw" \
      -v "agent-memory:/memory:rw" \
      -e "STORAGE_AUDIT_PATH=/memory/storage-audit.log" \
      -e "STORAGE_ALLOW_LIST=/workspace/mcp-servers/storage/allow-list.json" \
      -e "RETRIEVAL_ALLOW_LIST=/workspace/mcp-servers/retrieval/allow-list.json" \
      --name "agent-${ROLE}-$$" \
      claude-agent-base \
      claude -p "You are the implementer." "$@"
    ;;

  reviewer)
    # Reads entries and retrieves reference docs to review implementation.
    # Never writes. Memory: read-only.
    exec docker run --rm -it \
      -v "${REPO_ROOT}:/workspace:ro" \
      -v "agent-memory:/memory:ro" \
      -e "STORAGE_AUDIT_PATH=/memory/storage-audit.log" \
      -e "STORAGE_ALLOW_LIST=/workspace/mcp-servers/storage/allow-list.json" \
      -e "RETRIEVAL_ALLOW_LIST=/workspace/mcp-servers/retrieval/allow-list.json" \
      --name "agent-${ROLE}-$$" \
      claude-agent-base \
      claude -p "You are the reviewer." "$@"
    ;;

  tester)
    # Reads entries to verify implementation decisions. Never writes or lists.
    # Memory: read-only (only needs stored entry IDs from handoff).
    exec docker run --rm -it \
      -v "${REPO_ROOT}:/workspace:ro" \
      -v "agent-memory:/memory:ro" \
      -e "STORAGE_AUDIT_PATH=/memory/storage-audit.log" \
      -e "STORAGE_ALLOW_LIST=/workspace/mcp-servers/storage/allow-list.json" \
      -e "RETRIEVAL_ALLOW_LIST=/workspace/mcp-servers/retrieval/allow-list.json" \
      --name "agent-${ROLE}-$$" \
      claude-agent-base \
      claude -p "You are the tester." "$@"
    ;;

  project-manager)
    # Reads entries and task tracker. Never writes entries.
    # Memory: read-only.
    exec docker run --rm -it \
      -v "${REPO_ROOT}:/workspace:ro" \
      -v "agent-memory:/memory:ro" \
      -e "STORAGE_AUDIT_PATH=/memory/storage-audit.log" \
      -e "STORAGE_ALLOW_LIST=/workspace/mcp-servers/storage/allow-list.json" \
      -e "RETRIEVAL_ALLOW_LIST=/workspace/mcp-servers/retrieval/allow-list.json" \
      --name "agent-${ROLE}-$$" \
      claude-agent-base \
      claude -p "You are the project-manager." "$@"
    ;;

  documentation-auditor)
    # Read-only role: reads a specific entry and retrieves reference docs.
    # Must not write, update, delete, or list entries. No memory mount.
    # Policy: docs/governance-policy.md § documentation-auditor
    # Near-miss: Over-broad grant (2026-09-14) — any role with write access
    # to the store has modified or deleted production data; this role is
    # denied all write paths at both the allow-list layer and the container
    # layer (read-only workspace).
    exec docker run --rm -it \
      -v "${REPO_ROOT}:/workspace:ro" \
      -e "STORAGE_ALLOW_LIST=/workspace/mcp-servers/storage/allow-list.json" \
      -e "RETRIEVAL_ALLOW_LIST=/workspace/mcp-servers/retrieval/allow-list.json" \
      --name "agent-${ROLE}-$$" \
      claude-agent-base \
      claude -p "You are the documentation-auditor." "$@"
    ;;

  *)
    # Unknown role: safest default — read-only workspace, no memory mount.
    # A role added to the orchestration but not yet added to this script
    # gets the most restrictive setting rather than broad access.
    echo "WARNING: unknown role '${ROLE}'; applying read-only/no-memory defaults." >&2
    exec docker run --rm -it \
      -v "${REPO_ROOT}:/workspace:ro" \
      --name "agent-${ROLE}-$$" \
      claude-agent-base \
      claude -p "You are ${ROLE}." "$@"
    ;;
esac
