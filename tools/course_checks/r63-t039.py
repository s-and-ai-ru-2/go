#!/usr/bin/env python3
"""Isolated test runner for exercises/practice/accumulate (R63-T039)."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def find_go_binary() -> str:
    for candidate in (shutil.which("go"), "/opt/homebrew/bin/go", "/usr/local/go/bin/go"):
        if candidate and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    raise RuntimeError("go binary not found in PATH or standard locations")


def run_isolated(
    exercise_dir: Path,
    solution_override: Path | None = None,
    run_pattern: str | None = None,
) -> dict[str, object]:
    exercise_root = exercise_dir.resolve()
    config_path = exercise_root / ".meta" / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))

    solution_rel = Path(config["files"]["solution"][0])
    example_rel = Path(config["files"]["example"][0])
    test_rel = Path(config["files"]["test"][0])

    for rel in (solution_rel, example_rel, test_rel):
        target = (exercise_root / rel).resolve()
        target.relative_to(exercise_root)
        if not target.is_file():
            raise FileNotFoundError(f"Configured file missing: {target}")

    test_src = (exercise_root / test_rel).read_text(encoding="utf-8")
    # Count cases in accumulate_test.go `var tests = []struct ...`
    defined_cases = len(re.findall(r'"([^"]+)",\s*\n\s*\}', test_src))

    source_impl = solution_override.resolve() if solution_override else (exercise_root / example_rel)
    if not source_impl.is_file():
        raise FileNotFoundError(f"Solution override file missing: {source_impl}")

    go_bin = find_go_binary()
    with tempfile.TemporaryDirectory(prefix="accumulate-isolated-") as tmp_dir:
        tmp_ex = Path(tmp_dir) / exercise_root.name
        shutil.copytree(exercise_root, tmp_ex)
        shutil.copy2(source_impl, tmp_ex / solution_rel)

        cmd = [go_bin, "test", "-v", "-count=1"]
        if run_pattern:
            cmd.extend(["-run", run_pattern])
        cmd.append("./...")

        proc = subprocess.run(cmd, cwd=tmp_ex, capture_output=True, text=True, check=False)
        output = proc.stdout + proc.stderr

    executed_tests: list[dict[str, str]] = []
    for line in output.splitlines():
        m = re.match(r"^\s*---\s+(PASS|FAIL|SKIP):\s+(\S+)\s+\(", line)
        if m:
            executed_tests.append({"status": m.group(1), "name": m.group(2)})

    no_tests_to_run = "testing: warning: no tests to run" in output or len(executed_tests) == 0
    passed_count = sum(1 for t in executed_tests if t["status"] == "PASS")
    failed_count = sum(1 for t in executed_tests if t["status"] == "FAIL")

    ok = proc.returncode == 0 and not no_tests_to_run and failed_count == 0
    return {
        "status": "PASS" if ok else "FAIL",
        "returncode": proc.returncode,
        "executed_go_tests": len(executed_tests),
        "passed_go_tests": passed_count,
        "failed_go_tests": failed_count,
        "defined_cases_in_suite": defined_cases,
        "no_tests_to_run": no_tests_to_run,
        "output": output,
    }


def main(argv: list[str] | None = None) -> int:
    repo_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Run exercises/practice/accumulate in an isolated temp copy.")
    parser.add_argument(
        "--exercise-dir",
        type=Path,
        default=repo_root / "exercises" / "practice" / "accumulate",
        help="Path to the exercise directory",
    )
    parser.add_argument(
        "--solution",
        type=Path,
        default=None,
        help="Optional path to Go implementation to substitute for the learner stub",
    )
    parser.add_argument(
        "--run",
        dest="run_pattern",
        default=None,
        help="Optional -run regex passed to go test",
    )
    args = parser.parse_args(argv)

    result = run_isolated(args.exercise_dir, args.solution, args.run_pattern)
    print(json.dumps({k: v for k, v in result.items() if k != "output"}, indent=2))
    if result["status"] != "PASS":
        print(result["output"], file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
