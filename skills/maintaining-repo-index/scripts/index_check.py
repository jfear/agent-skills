#!/usr/bin/env python3
"""Check a directory's index.json against its immediate non-hidden subdirectories.

Usage:
    python3 index_check.py <root> [--json] [--no-hints]

The script only reads files and prints a report. It never edits index.json or
the indexed directories.

Exit status:
    0  index is consistent
    1  missing entries, stale entries, or invalid entries were found
    2  usage or fatal error
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

REQUIRED_LISTS = ("tags", "whenToUse", "whereToLook")
LIST_BOUNDS = {"tags": (3, 6), "whenToUse": (1, 3), "whereToLook": (1, 5)}
VALID_KINDS = {"third-party", "personal", "fork"}
MANIFEST_NAMES = (
    "pyproject.toml",
    "pixi.toml",
    "Cargo.toml",
    "package.json",
    "go.mod",
    "CMakeLists.txt",
    "Makefile",
    "justfile",
    "build.gradle",
    "build.gradle.kts",
    "flake.nix",
    "compose.yaml",
    "docker-compose.yml",
)
AGENT_FILE_NAMES = ("AGENTS.md", "AGENT.md", "CLAUDE.md", "AGENTS.override.md")


def discover_dirs(root: Path) -> list[str]:
    return sorted(
        p.name
        for p in root.iterdir()
        if p.is_dir() and not p.name.startswith(".")
    )


def git_remote(repo: Path) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(repo), "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    value = result.stdout.strip()
    return value or None


def readme_hint(repo: Path) -> tuple[str | None, str | None]:
    candidates = [p for p in repo.iterdir() if p.is_file() and p.name.lower() == "readme.md"]
    if not candidates:
        return None, None
    candidate = candidates[0]
    try:
        lines = candidate.read_text(errors="replace").splitlines()[:100]
    except OSError:
        return None, None

    title = None
    paragraph: list[str] = []
    for raw in lines:
        line = raw.strip()
        if line.startswith("# ") and title is None:
            title = line[2:].strip()
            continue
        if line.startswith("#"):
            if paragraph:
                break
            continue
        if not line:
            if paragraph:
                break
            continue
        if line.startswith(("```", "<", "---", "[![", "![")) or "shields.io" in line:
            if paragraph:
                break
            continue
        cleaned = re.sub(r"!\[.*?\]\(.*?\)", "", line).strip()
        if cleaned:
            paragraph.append(cleaned)
            if sum(len(part) for part in paragraph) > 500:
                break

    summary = " ".join(paragraph).strip()
    return title, (summary[:500] if summary else None)


def hints_for(repo: Path) -> dict:
    title, summary = readme_hint(repo)
    dirs = []
    files = []
    try:
        children = sorted(repo.iterdir(), key=lambda p: p.name.lower())
    except OSError:
        children = []
    for child in children:
        if child.name.startswith("."):
            continue
        if child.is_dir():
            dirs.append(child.name)
        elif child.is_file():
            files.append(child.name)

    return {
        "upstream": git_remote(repo),
        "readmeFile": next(
            (p.name for p in repo.iterdir() if p.is_file() and p.name.lower() == "readme.md"),
            None,
        ),
        "readmeTitle": title,
        "readmeSummary": summary,
        "agentFiles": [name for name in AGENT_FILE_NAMES if (repo / name).is_file()],
        "manifests": [name for name in MANIFEST_NAMES if (repo / name).is_file()],
        "topLevelDirs": dirs[:12],
        "topLevelFiles": files[:12],
    }


def validate_entry(root: Path, name: str, entry: object) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(entry, dict):
        return ["entry must be a JSON object"], warnings

    description = entry.get("description")
    if not isinstance(description, str) or not description.strip():
        errors.append("description must be a non-empty string")

    for field in REQUIRED_LISTS:
        value = entry.get(field)
        if not isinstance(value, list) or not value:
            errors.append(f"{field} must be a non-empty array")
            continue
        if any(not isinstance(item, str) or not item.strip() for item in value):
            errors.append(f"{field} items must be non-empty strings")
            continue
        minimum, maximum = LIST_BOUNDS[field]
        if not minimum <= len(value) <= maximum:
            errors.append(
                f"{field} must contain {minimum}-{maximum} items (got {len(value)})"
            )
        if len(set(value)) != len(value):
            warnings.append(f"{field} contains duplicate items")

    tags = entry.get("tags")
    if isinstance(tags, list):
        for tag in tags:
            if isinstance(tag, str) and tag != tag.lower():
                errors.append(f"tag must be lowercase: {tag}")

    where = entry.get("whereToLook")
    repo = root / name
    if isinstance(where, list) and repo.is_dir():
        for item in where:
            if not isinstance(item, str) or not item.strip():
                continue
            rel = Path(item)
            if rel.is_absolute() or ".." in rel.parts or item.startswith("~"):
                errors.append(f"whereToLook path must stay inside the repo: {item}")
            elif not (repo / rel).exists():
                errors.append(f"whereToLook path not found: {item}")
            elif (repo / rel).is_dir() and not item.endswith("/"):
                errors.append(f"whereToLook directory must end with '/': {item}")
            elif (repo / rel).is_file() and item.endswith("/"):
                errors.append(f"whereToLook file must not end with '/': {item}")

    upstream = entry.get("upstream")
    if upstream is not None and (not isinstance(upstream, str) or not upstream.strip()):
        errors.append("upstream must be a non-empty string when present")

    kind = entry.get("kind")
    if kind is not None and kind not in VALID_KINDS:
        errors.append(f"kind must be one of: {', '.join(sorted(VALID_KINDS))}")

    notes = entry.get("notes")
    if notes is not None and (not isinstance(notes, str) or not notes.strip()):
        errors.append("notes must be a non-empty string when present")

    allowed = {"description", "tags", "whenToUse", "whereToLook", "upstream", "kind", "notes"}
    for key in entry:
        if key not in allowed:
            warnings.append(f"unknown field: {key}")

    return errors, warnings


def check(root: Path, include_hints: bool) -> dict:
    dirs = discover_dirs(root)
    index_path = root / "index.json"
    report: dict = {
        "root": str(root),
        "indexPath": str(index_path),
        "indexExists": index_path.is_file(),
        "consistent": False,
        "missing": [],
        "stale": [],
        "invalid": [],
        "warnings": [],
        "hints": {},
    }

    entries: dict = {}
    if not index_path.is_file():
        report["missing"] = dirs
        report["warnings"].append("index.json does not exist")
    else:
        try:
            data = json.loads(index_path.read_text())
        except (OSError, json.JSONDecodeError) as exc:
            report["invalid"].append({"name": "(index.json)", "errors": [str(exc)]})
            data = None

        if isinstance(data, dict):
            if data.get("version") != 1:
                report["invalid"].append(
                    {"name": "(index.json)", "errors": ["version must be 1"]}
                )
            unknown_top = set(data) - {"version", "entries"}
            for key in sorted(unknown_top):
                report["warnings"].append(f"unknown top-level field: {key}")
            if not isinstance(data.get("entries"), dict):
                report["invalid"].append(
                    {"name": "(index.json)", "errors": ["entries must be an object"]}
                )
            else:
                entries = data["entries"]
                if list(entries.keys()) != sorted(entries.keys()):
                    report["invalid"].append(
                        {
                            "name": "(index.json)",
                            "errors": ["entries keys must be sorted alphabetically"],
                        }
                    )
        elif data is not None:
            report["invalid"].append(
                {"name": "(index.json)", "errors": ["top-level value must be an object"]}
            )

    dir_set = set(dirs)
    entry_names = set(entries.keys())
    report["missing"] = sorted(dir_set - entry_names)
    report["stale"] = sorted(entry_names - dir_set)

    for name in sorted(entry_names & dir_set):
        errors, warnings = validate_entry(root, name, entries[name])
        if errors:
            report["invalid"].append({"name": name, "errors": errors})
        for warning in warnings:
            report["warnings"].append(f"{name}: {warning}")

    if include_hints:
        for name in report["missing"]:
            report["hints"][name] = hints_for(root / name)

    report["consistent"] = not (
        report["missing"] or report["stale"] or report["invalid"]
    )
    return report


def print_human(report: dict) -> None:
    print(f"root:  {report['root']}")
    print(f"index: {report['indexPath']}{'' if report['indexExists'] else ' (missing)'}")

    for section in ("missing", "stale"):
        items = report[section]
        print(f"{section}: {len(items)}")
        for name in items:
            print(f"  - {name}")
            hint = report["hints"].get(name)
            if not hint:
                continue
            if hint.get("upstream"):
                print(f"      upstream: {hint['upstream']}")
            if hint.get("readmeTitle"):
                print(f"      title: {hint['readmeTitle']}")
            if hint.get("readmeSummary"):
                print(f"      summary: {hint['readmeSummary']}")
            if hint.get("agentFiles"):
                print(f"      agent files: {', '.join(hint['agentFiles'])}")
            if hint.get("manifests"):
                print(f"      manifests: {', '.join(hint['manifests'])}")
            if hint.get("topLevelDirs"):
                print(f"      dirs: {', '.join(hint['topLevelDirs'])}")
            if hint.get("topLevelFiles"):
                print(f"      files: {', '.join(hint['topLevelFiles'])}")

    invalid = report["invalid"]
    print(f"invalid: {len(invalid)}")
    for item in invalid:
        print(f"  - {item['name']}")
        for error in item["errors"]:
            print(f"      {error}")

    warnings = report["warnings"]
    if warnings:
        print(f"warnings: {len(warnings)}")
        for warning in warnings:
            print(f"  - {warning}")

    print("OK" if report["consistent"] else "index needs attention")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", help="directory containing index.json and the indexed subdirectories")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    parser.add_argument("--no-hints", action="store_true", help="omit hints for missing entries")
    args = parser.parse_args()

    root = Path(args.root).expanduser().resolve()
    if not root.is_dir():
        print(f"error: not a directory: {root}", file=sys.stderr)
        return 2

    report = check(root, not args.no_hints)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print_human(report)
    return 0 if report["consistent"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
