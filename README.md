# Agent Skills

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

- `using-openspec-superpowers`: durable OpenSpec governance with Superpowers execution discipline.
- `maintaining-repo-index`: use and maintain `index.json` catalogs for local repository/project roots such as `~/Sources` and `~/Projects`.
