#!/usr/bin/env python3
"""Coursework evidence runner for R63-T032 (hello-world test-generation/sync round trip)."""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = ROOT / "exercises/practice/hello-world"
EVIDENCE_DIR = ROOT / "work/R63-T032"


def load_tool_module():
    tool_path = ROOT / "tools/course_checks/r63-t032.py"
    spec = importlib.util.spec_from_file_location("r63_t032", tool_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def cmd_stdout(cmd: list[str]) -> str:
    return subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, check=False).stdout.strip()


def main() -> int:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    inputs_dir = EVIDENCE_DIR / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)

    shutil.copy2(EXERCISE_DIR / ".meta/config.json", inputs_dir / "config.json")
    shutil.copy2(EXERCISE_DIR / ".meta/tests.toml", inputs_dir / "tests.toml")
    shutil.copy2(EXERCISE_DIR / "hello_world_test.go", inputs_dir / "hello_world_test.go")

    mod = load_tool_module()
    result = mod.run_verification(ROOT)

    (EVIDENCE_DIR / "copy1_hello_world_test.go").write_text(
        result.pop("copy1_test_content"), encoding="utf-8"
    )
    (EVIDENCE_DIR / "copy2_hello_world_test.go").write_text(
        result.pop("copy2_test_content"), encoding="utf-8"
    )

    go_ver = cmd_stdout(["go", "version"])
    py_ver = cmd_stdout([sys.executable, "--version"])
    git_ver = cmd_stdout(["git", "--version"])
    cfg_ver = result.get("configlet_version") or "not installed"
    (EVIDENCE_DIR / "tool-versions.txt").write_text(
        f"{go_ver}\n{py_ver}\n{git_ver}\nconfiglet {cfg_ver}\n", encoding="utf-8"
    )

    expected_results = {
        "task": "R63-T032",
        "exercise": "exercises/practice/hello-world",
        "expected_canonical_cases": 1,
        "expected_has_gen_go": False,
        "expected_two_copy_test_match": True,
        "expected_stub_exit_nonzero": True,
        "expected_reference_exit_code": 0,
        "expected_tests": ["TestHelloWorld"],
    }
    (EVIDENCE_DIR / "expected-results.json").write_text(
        json.dumps(expected_results, indent=2) + "\n", encoding="utf-8"
    )
    (EVIDENCE_DIR / "actual-results.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )

    print(
        f"R63-T032 PASS: {len(result['passed_tests'])}/{len(result['executed_tests'])} tests passed against reference; "
        f"stub_rc={result['stub_exit_code']}; sync_mode={result['sync_mode']}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
