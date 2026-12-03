# Vendored skills

The following skill folders were copied from https://github.com/jeffallan/claude-skills
(MIT License, Copyright (c) 2025 jeffallan; see `VENDORED-LICENSE`) at version 0.4.20, on
2026-12-02, so that every person who pulls this repo has the same generic expertise without
installing a plugin, and so an upstream change cannot alter how the agents behave overnight:

feature-forge, architecture-designer, api-designer, spec-miner, the-fool, fullstack-guardian,
legacy-modernizer, python-pro, django-expert, javascript-pro, postgres-pro, sql-pro,
database-optimizer, security-reviewer, secure-code-guardian, code-reviewer, test-master,
playwright-expert, debugging-wizard, devops-engineer, sre-engineer, monitoring-expert,
cloud-architect, code-documenter, prompt-engineer, atlassian-mcp.

Not copied, because nothing here uses them: the React, Next.js, TypeScript, mobile, game,
embedded, Kubernetes, Terraform, microservices, GraphQL, WebSocket, MCP and CLI skills and
the other language skills. `pandas-pro`, `rag-architect`, `ml-pipeline` and
`fine-tuning-expert` exist upstream and were left out until the project has a use for them.

They are generic. This project's rules live in the skills written here:
baseball-overview, baseball-analysis-guide, baseball-project, baseball-team,
frontend-conventions, backend-conventions, testing-playbook, pr-workflow, slop-check and
sync-docs. Where a vendored skill and a project skill disagree, the project skill wins.
Several vendored skills assume tools this project has not adopted (Django REST Framework,
JWT, pytest, mypy, ruff, Docker, Kubernetes); treat those as technique to draw on, not as
decisions that were made.

To refresh a vendored skill, copy its folder again from the upstream tag and note the
version here. Do not edit them in place; put project-specific guidance in the project
skills instead.
