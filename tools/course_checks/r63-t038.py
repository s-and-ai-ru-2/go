#!/usr/bin/env python3
"""Metadata and path/configuration checker for exercises/practice/octal (R63-T038)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


REQUIRED_ROLES = ("solution", "test", "example")
OPTIONAL_ROLES = ("editor",)


def validate_exercise_config(exercise_dir: Path, config_path: Path | None = None) -> dict[str, list[str]]:
    exercise_root = exercise_dir.resolve()
    cfg_path = (config_path or (exercise_root / ".meta" / "config.json")).resolve()
    if not cfg_path.is_file():
        raise ValueError(f"Config file not found: {cfg_path}")

    data = json.loads(cfg_path.read_text(encoding="utf-8"))
    files = data.get("files")
    if not isinstance(files, dict):
        raise ValueError("Missing or invalid 'files' object in config.json")

    resolved: dict[str, list[str]] = {}
    for role in REQUIRED_ROLES:
        entries = files.get(role)
        if not isinstance(entries, list) or not entries:
            raise ValueError(f"Missing required '{role}' file list in config.json")

    for role in REQUIRED_ROLES + OPTIONAL_ROLES:
        if role not in files:
            continue
        entries = files[role]
        if not isinstance(entries, list):
            raise ValueError(f"Role '{role}' must be a list")
        role_paths: list[str] = []
        for raw in entries:
            if not isinstance(raw, str) or not raw:
                raise ValueError(f"Invalid empty/non-string path in '{role}'")
            rel = Path(raw)
            if rel.is_absolute() or ".." in rel.parts:
                raise ValueError(f"Parent traversal or absolute path rejected in '{role}': {raw}")
            target = (exercise_root / rel).resolve()
            try:
                target.relative_to(exercise_root)
            except ValueError as exc:
                raise ValueError(f"Path escapes exercise directory in '{role}': {raw}") from exc
            if not target.is_file():
                raise ValueError(f"Declared '{role}' file does not exist: {raw}")
            role_paths.append(raw)
        resolved[role] = role_paths

    return resolved


def main(argv: list[str] | None = None) -> int:
    repo_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Validate exercise .meta/config.json file-role paths.")
    parser.add_argument(
        "--exercise-dir",
        type=Path,
        default=repo_root / "exercises" / "practice" / "octal",
        help="Path to the exercise directory",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Optional override path to config.json",
    )
    args = parser.parse_args(argv)

    try:
        resolved = validate_exercise_config(args.exercise_dir, args.config)
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1

    print(json.dumps({"status": "PASS", "exercise": str(args.exercise_dir), "files": resolved}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
