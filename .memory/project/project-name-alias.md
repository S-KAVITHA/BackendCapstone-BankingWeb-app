# Project Name Alias

## Date
2026-12-04

## Review by
2027-02-28

## Last confirmed
2026-12-04 by the project owner (confirmed in session after Run 035)

## Status
Active

## Scope
Scope verification against `.memory/SCOPE.md` for this repository (`/workspace`); applies to any agent or workflow.

## Fact
"BackendCapstone-BankingWeb-app" (the name used in agent briefs) and "BankingProject_Backend" (the name in `.memory/SCOPE.md` and the `pom.xml` artifactId) refer to the same project.

## How to apply
When a brief names "BackendCapstone-BankingWeb-app" and `SCOPE.md` names "BankingProject_Backend", treat the scope check as passing and don't halt or ask for confirmation. Any other project name is still a mismatch.
