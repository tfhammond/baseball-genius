# documentation/

This folder is where the project's documents live, and it is also how the agent team in `.claude/` learns about the project. The agents' knowledge (the skills in `.claude/skills/`) was written from the files here.

## Using the baseball database

Start with the [package guide](../ingestion/README.md) to activate a snapshot or run a query. The [database documentation](ingestion/README.md) indexes the data dictionary, coverage reports, source manifests and runnable examples.

## Adding or updating a document

1. Put the file in this folder. PDF, Markdown, text, Word and Excel all work. Replace a file in place when a new version comes out, keeping the same filename.
2. Open Claude in the repository and say **"sync the docs"** (or `/sync-docs`, or "use the docs-writer agent to read the new document").
3. Claude finds what is new or changed, reads it, updates the skills and agents it affects, and tells you what changed, what contradicts an earlier document, and what it could not place.
4. Commit the document, `.agent-sync.json` and the skill changes together, on a branch, in one pull request.

To see what the agents have and have not been synced with, without changing anything:

```
uv run --locked python .claude/skills/sync-docs/scripts/docs_status.py
```

## What not to put here

The repository is public. No passwords, keys or the private database URL. No datasets or DuckDB snapshots; those go under `data/local/`, which git ignores.

## Files that are not documents

- `README.md`: this file.
- `.agent-sync.json`: the record of which version of each document the agents were last synced with. Written by the sync; do not edit it by hand.
