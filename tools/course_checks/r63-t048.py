#!/usr/bin/env python3
"""R63-T048: validate the `files` map in an exercise's .meta/config.json.

Usage:
    python3 tools/course_checks/r63-t048.py [EXERCISE_DIR ...]

With no arguments it checks exercises/practice/triangle. For each exercise it:

* parses `.meta/config.json` and reads its `files` object (no filename guessing);
* requires non-empty `solution`, `test` and `example` (or `exemplar`) lists of
  relative paths;
* rejects absolute paths and `..` traversal, and resolves every path (following
  symlinks) to make sure it stays inside the exercise directory;
* confirms every declared file exists;
* cross-checks the declarations against what the tooling actually uses:
  - every `*_test.go` file in the exercise root is declared under `files.test`
    (the Go test runner compiles all of them, declared or not);
  - `files.solution[0]` is `<slug with - replaced by _>.go`, the stub name that
    bin/run-tests derives from the directory name;
  - `files.example[0]` is the file bin/run-tests falls back to
    (`.meta/exemplar.go` if it exists, otherwise `.meta/example.go`).

Exit status: 0 when every exercise is valid, 1 otherwise. Nothing is written.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT = REPO / "exercises" / "practice" / "triangle"
ROLES = ("solution", "test", "example")


def validate(exercise: Path) -> tuple[dict[str, list[str]], list[str]]:
    """Return (declared files by role, list of problems). No problems == valid."""
    problems: list[str] = []
    declared: dict[str, list[str]] = {}
    exercise = Path(exercise)
    cfg_path = exercise / ".meta" / "config.json"
    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return declared, [f"missing config: {cfg_path}"]
    except json.JSONDecodeError as exc:
        return declared, [f"invalid JSON in {cfg_path}: {exc}"]

    files = cfg.get("files")
    if not isinstance(files, dict):
        return declared, ["config.json has no `files` object"]

    root = exercise.resolve()
    for role in ROLES:
        # Concept exercises name the reference `exemplar`; bin/verify-exercises-in-docker
        # reads `.files | (.example // .exemplar)`, so accept either key.
        entries = files.get(role) if role != "example" else files.get("example") or files.get("exemplar")
        if not isinstance(entries, list) or not entries:
            problems.append(f"files.{role}: must be a non-empty list")
            continue
        declared[role] = []
        for rel in entries:
            if not isinstance(rel, str) or not rel:
                problems.append(f"files.{role}: non-string entry {rel!r}")
                continue
            declared[role].append(rel)
            if os.path.isabs(rel) or ".." in Path(rel).parts:
                problems.append(f"files.{role}: {rel} escapes the exercise directory")
                continue
            resolved = (exercise / rel).resolve()
            if resolved != root and root not in resolved.parents:
                problems.append(f"files.{role}: {rel} resolves outside the exercise directory")
                continue
            if not resolved.is_file():
                problems.append(f"files.{role}: {rel} does not exist")

    if problems:
        return declared, problems

    # Cross-checks against how the tooling finds files.
    on_disk_tests = sorted(p.name for p in exercise.glob("*_test.go"))
    undeclared = [t for t in on_disk_tests if t not in declared["test"]]
    if undeclared:
        problems.append(f"files.test: test files on disk but not declared: {undeclared}")

    stub = exercise.name.replace("-", "_") + ".go"
    if declared["solution"][0] != stub:
        problems.append(f"files.solution[0]: {declared['solution'][0]} != {stub} "
                        "(the stub name bin/run-tests derives from the directory)")

    runner_ref = ".meta/exemplar.go" if (exercise / ".meta" / "exemplar.go").is_file() else ".meta/example.go"
    if declared["example"][0] != runner_ref:
        problems.append(f"files.example[0]: {declared['example'][0]} != {runner_ref} "
                        "(the reference bin/run-tests copies over the stub)")
    return declared, problems


def main(argv: list[str]) -> int:
    targets = [Path(a) for a in argv] or [DEFAULT]
    rc = 0
    for ex in targets:
        declared, problems = validate(ex)
        status = "OK" if not problems else "INVALID"
        print(f"{status}: {ex}")
        for role in ROLES:
            if role in declared:
                print(f"  {role:<8} {', '.join(declared[role])}")
        for p in problems:
            print(f"  problem: {p}")
        rc |= bool(problems)
    return int(rc)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
