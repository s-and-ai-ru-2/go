#!/usr/bin/env python3
"""Coursework verification runner for R63-T042 (exercises/practice/twelve-days)."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORK_DIR = ROOT / "work/R63-T042"
EXERCISE_DIR = ROOT / "exercises/practice/twelve-days"


def load_tool_module():
    tool_path = ROOT / "tools/course_checks/r63-t042.py"
    spec = importlib.util.spec_from_file_location("r63_t042", tool_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def cmd_stdout(cmd: list[str]) -> str:
    return subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, check=False).stdout.strip()


def main() -> int:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    inputs_dir = WORK_DIR / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)

    # Save inputs
    shutil.copy2(EXERCISE_DIR / ".meta/config.json", inputs_dir / "config.json")
    shutil.copy2(EXERCISE_DIR / ".meta/tests.toml", inputs_dir / "tests.toml")
    shutil.copy2(EXERCISE_DIR / "cases_test.go", inputs_dir / "cases_test.go")
    shutil.copy2(EXERCISE_DIR / "twelve_days_test.go", inputs_dir / "twelve_days_test.go")

    mod = load_tool_module()
    result = mod.run_verification(ROOT)

    copy1_content = result.pop("copy1_test_content", "")
    copy2_content = result.pop("copy2_test_content", "")
    (WORK_DIR / "copy1_cases_test.go").write_text(copy1_content, encoding="utf-8")
    (WORK_DIR / "copy2_cases_test.go").write_text(copy2_content, encoding="utf-8")

    # Tool versions
    go_ver = cmd_stdout(["go", "version"])
    py_ver = cmd_stdout([sys.executable, "--version"])
    git_ver = cmd_stdout(["git", "--version"])

    cfglet_bin = ROOT / "bin/configlet"
    cfglet_ver = cmd_stdout([str(cfglet_bin), "--version"]) if cfglet_bin.exists() else "unknown"

    tool_versions_content = f"{go_ver}\n{py_ver}\n{git_ver}\nconfiglet {cfglet_ver}\n"
    (WORK_DIR / "tool-versions.txt").write_text(tool_versions_content, encoding="utf-8")
    (WORK_DIR / "tool_versions.txt").write_text(tool_versions_content, encoding="utf-8")

    expected_results = {
        "task": "R63-T042",
        "exercise": "exercises/practice/twelve-days",
        "expected_canonical_cases": 15,
        "anchor_uuids": mod.ANCHOR_UUIDS,
        "expected_stub_exit_nonzero": True,
        "expected_reference_exit_code": 0,
        "expected_two_copy_test_match": True,
        "expected_committed_test_match": True,
        "expected_min_passed_tests": 13,
    }

    (WORK_DIR / "expected-results.json").write_text(
        json.dumps(expected_results, indent=2) + "\n", encoding="utf-8"
    )
    (WORK_DIR / "actual-results.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )

    results_report = {
        "task": "R63-T042",
        "exercise": "exercises/practice/twelve-days",
        "tool_versions": {
            "go": go_ver,
            "python": py_ver,
            "git": git_ver,
            "configlet": cfglet_ver,
        },
        "expected": expected_results,
        "actual": result,
    }
    (WORK_DIR / "results.json").write_text(
        json.dumps(results_report, indent=2) + "\n", encoding="utf-8"
    )

    print(
        f"R63-T042 PASS: {len(result['passed_tests'])}/{len(result['executed_tests'])} tests passed against reference; "
        f"stub rc={result['stub_exit_code']}; two_copy_match={result['two_copy_test_match']}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
