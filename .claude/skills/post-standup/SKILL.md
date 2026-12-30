---
name: post-standup
description: Posts a formatted daily standup update to a Slack channel using the Slack MCP server. Use when the user wants to share what they worked on yesterday, what they're working on today, and any blockers.
activation_scope:
  allowed_roles:
    - orchestrator
    - project-manager
  denied_roles:
    - documentation-auditor
    - planner
    - implementer
    - reviewer
    - tester
  denial_reason: >
    Standup posting is a workflow-state operation that requires Slack MCP
    access and knowledge of cross-role progress. Roles that perform focused
    read-only or single-operation jobs (documentation-auditor, planner,
    implementer, reviewer, tester) are denied to prevent unauthorized
    external communications and to enforce least-privilege scope.
---

## Steps
Ask the user for the following information if it has not already been provided:
- What did you work on yesterday?
- What are you working on today?
- Any blockers?
- Which Slack channel to post to (default: #standup)

Format the message as:
*Standup Update*
- Yesterday: [yesterday's work]
- Today: [today's work]
- Blockers: [blockers, or "None"]

Post the formatted message to the specified channel using the Slack MCP tool. Confirm to the user that the message was sent, including the channel name and a preview of the first line.

## Troubleshooting
If the Slack MCP server is unavailable, tell the user that SLACK_BOT_TOKEN and SLACK_TEAM_ID may not be set and suggest restarting the container.
