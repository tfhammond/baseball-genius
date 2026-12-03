Read `CLAUDE.md` for project context, repository rules, and development commands.
Follow its rules for the shared PostgreSQL database, secrets, Git, and baseball
statistics. Continue on the current feature branch when it contains the user's
in-progress work.

Use the [package guide](ingestion/README.md) and [operator runbook](documentation/ingestion/runbook.md) for ingestion commands and release checks.

Use the following files as task guidance.

- Product scope and current state: `.claude/skills/baseball-project/SKILL.md`
- Baseball answers and data accuracy: `.claude/skills/baseball-analysis-guide/SKILL.md`
- Django and ingestion changes: `.claude/skills/backend-conventions/SKILL.md`
- Verification: `.claude/skills/testing-playbook/SKILL.md`
- Pull requests: `.claude/skills/pr-workflow/SKILL.md`

Use the role descriptions in `.claude/agents/` when the user requests a
specialist perspective. The name prompt, product-manager startup, and
automatic delegation in `CLAUDE.md` are Claude Code session conventions.
