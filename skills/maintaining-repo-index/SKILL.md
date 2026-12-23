---
name: maintaining-repo-index
description: Maintain and use index.json catalogs for local directory roots such as ~/Sources (read-only third-party tools) and ~/Projects (active projects). Use when looking for a repository or project to inspect, cloning a useful third-party repo into ~/Sources, checking for missing or stale index entries, or adding or refreshing entries.
license: MIT
---

# Maintaining repository indexes

## Roots and rules

- `~/Sources` holds third-party tools and references. Treat every subdirectory as **read-only**: never edit, commit, push, or run mutating commands inside a repo. Keep repos as single-commit shallow clones: clone with `~/Sources/shallow-clone <owner/repo|url>` and update all repos with `~/Sources/pull-all` (use `--convert` to shrink existing full clones). Catalog: `~/Sources/index.json`.
- `~/Projects` holds the owner's active projects. Usually git-versioned, but not required. Catalog: `~/Projects/index.json`.
- The index lives at the root only. Adding or editing an entry must never modify an indexed directory.

During research or exploration, if a third-party repository would be useful:
1. Shallow-clone it into `~/Sources` with `~/Sources/shallow-clone <url>` (do not use a full `git clone`).
2. Run the check script below, then add an entry for it to `~/Sources/index.json`.
3. Re-run the check script immediately after updating `index.json` and fix every reported problem before finishing.

## Lookup workflow

When asked to find or choose a repository/project, read the appropriate `index.json` first. Match against `tags` and `whenToUse`, then open the paths in `whereToLook` (agent-instruction files first, such as `AGENTS.md` or `CLAUDE.md`) instead of scanning sibling directories.

## Check and update workflow

Run the bundled checker from this skill directory:

```bash
python3 scripts/index_check.py ~/Sources
python3 scripts/index_check.py ~/Projects
```

Add `--json` for machine-readable output or `--no-hints` to omit hints. The script lists missing entries (directories without an entry), stale entries (entry without a directory), invalid entries (schema, field bounds, path, sorted keys, or trailing-slash violations), and warnings. It does not edit anything and exits non-zero when the index needs attention.

Always re-run the checker after any update to `index.json`—adding, refreshing, or removing entries—and fix every error until it exits 0 before finishing.

For each missing directory:
1. Use the script's hints (git remote, README title/summary, agent files, manifests, top-level layout) and inspect only lightweight signals. Do not deeply traverse large repositories.
2. Read `AGENTS.md`/`CLAUDE.md` if present, plus enough of the README to state the purpose accurately.
3. Add one entry keyed by the exact directory name. Preserve all existing entries unless the owner asks to refresh them.
4. Re-run the checker and fix any invalid `whereToLook` paths.

Stale entries: report them to the owner and ask before removing; do not silently delete. After removing any entry, re-run the checker. Refresh an existing entry only when its repository purpose or entry points clearly changed, or when the owner asks.

## Index schema

`index.json` is strict JSON (no comments, no trailing commas):

```json
{
  "version": 1,
  "entries": {
    "llama.cpp": {
      "description": "Local LLM inference engine with GGUF conversion and CPU/CUDA backends.",
      "tags": ["llm", "inference", "gguf", "cuda", "c++"],
      "whenToUse": [
        "Running or benchmarking local models",
        "Inspecting GGUF parsing, conversion, or llama.cpp internals"
      ],
      "whereToLook": ["AGENTS.md", "README.md", "docs/", "src/", "examples/"],
      "upstream": "https://github.com/ggml-org/llama.cpp.git",
      "kind": "third-party"
    }
  }
}
```

Required fields for every entry:

- `description` — one or two sentences: what it is and its scope. Do not paste the README.
- `tags` — 3–6 short lowercase keywords for filtering/grep.
- `whenToUse` — 1–3 concrete tasks or questions that should send an agent here.
- `whereToLook` — 1–5 existing repo-relative paths to start from; prefer agent instruction files, README, docs, main source dirs, examples. Directories end with `/`.

Optional fields:

- `upstream` — canonical git remote URL, when a remote exists.
- `kind` — `third-party`, `personal`, or `fork`.
- `notes` — one short caveat, e.g. "generated; do not edit" or "large monorepo".

Keep entries lightweight. Omit volatile or easily rediscovered facts (stars, sizes, commits, branches, dependency lists, file inventories) and do not add a status field. Format the file with two-space indentation and a trailing newline; keep entry keys sorted alphabetically for reviewable diffs.
