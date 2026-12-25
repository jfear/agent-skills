# Agent Skills

> **Archived / moved.** The skills are no longer part of this repository.
> They now live in [jfear/dotfiles](https://github.com/jfear/dotfiles)
> (`dot_agents/skills/` → installed to `~/.agents/skills/`, the cross-tool
> Agent Skills location auto-discovered by Pi and Claude Code); the OpenSpec
> schemas moved to `dot_config/openspec/` in the same repo. This repo is kept
> only for history.

Version-controlled personal Agent Skills source.

## Pi installation

Add the repository's `skills` directory to `~/.pi/agent/settings.json`:

```json
{
  "skills": ["/home/jfear/Projects/agent-skills/skills"]
}
```

Start a fresh Pi session after changing settings. Project adapters may add repository-specific constraints to the generic skills.

## Contents

- `maintaining-repo-index`: use and maintain `index.json` catalogs for local repository/project roots such as `~/Sources` and `~/Projects`.
