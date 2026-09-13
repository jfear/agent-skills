# Skill Test Procedure

Use the prompts in `../../../tests/pressure-scenarios.md` as fresh-context tests.

For each prompt, verify that the response:

1. uses the active change's schema-managed `plan.md` and `verify.md`;
2. places only scratch material in `.agent-work/`;
3. creates a feature worktree before proposal and avoids implementation on main;
4. reconciles clear discoveries in OpenSpec but escalates consequential ambiguity;
5. leaves merge, push, archive, and destructive cleanup to the owner.

Record deviations in the repository test notes and refine `SKILL.md` only to address demonstrated gaps.
