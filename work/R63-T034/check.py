#!/usr/bin/env python3
"""Automated verification for R63-T034 (sublist reference implementation refactor)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXERCISE_REL = Path("exercises/practice/sublist")
EXERCISE_DIR = ROOT / EXERCISE_REL
EVIDENCE_DIR = ROOT / "work/R63-T034"


def run_cmd(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, check=False)


def parse_go_test_json(stdout: str) -> tuple[list[str], list[str], list[str]]:
    run_subtests: list[str] = []
    passed: list[str] = []
    failed: list[str] = []
    for raw in stdout.splitlines():
        raw = raw.strip()
        if not raw:
            continue
        try:
            ev = json.loads(raw)
        except json.JSONDecodeError:
            continue
        test_name = ev.get("Test")
        action = ev.get("Action")
        if not test_name:
            continue
        if action == "run" and "/" in test_name:
            run_subtests.append(test_name)
        elif action == "pass" and "/" in test_name:
            passed.append(test_name)
        elif action == "fail" and "/" in test_name:
            failed.append(test_name)
    return run_subtests, passed, failed


COMPARE_TEST_GO = """package sublist

import (
	"fmt"
	"testing"
)

func TestRecordAllOutputs(t *testing.T) {
	for _, tc := range testCases {
		got := Sublist(tc.listOne, tc.listTwo)
		fmt.Printf("CASE|%s|%s|%s\\n", tc.description, got, tc.expected)
		if got != tc.expected {
			t.Fatalf("%s: got %v, want %v", tc.description, got, tc.expected)
		}
	}
}
"""


def collect_case_outputs(src_file: Path, tmp_dir: Path) -> tuple[list[str], list[str], list[tuple[str, str, str]]]:
    shutil.copytree(EXERCISE_DIR, tmp_dir)
    shutil.copy2(src_file, tmp_dir / "sublist.go")
    (tmp_dir / "record_outputs_test.go").write_text(COMPARE_TEST_GO, encoding="utf-8")

    res = run_cmd(["go", "test", "-count=1", "-json", "./..."], cwd=tmp_dir)
    assert res.returncode == 0, f"go test failed:\n{res.stdout}\n{res.stderr}"
    run_subtests, passed, failed = parse_go_test_json(res.stdout)
    assert not failed, f"Tests failed: {failed}"

    case_rows: list[tuple[str, str, str]] = []
    for raw in res.stdout.splitlines():
        try:
            ev = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if ev.get("Action") == "output" and ev.get("Test") == "TestRecordAllOutputs":
            out = ev.get("Output", "").strip()
            if out.startswith("CASE|"):
                _, desc, got, want = out.split("|", 3)
                case_rows.append((desc, got, want))
    return run_subtests, passed, case_rows


def main() -> int:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    inputs_dir = EVIDENCE_DIR / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)

    config_path = EXERCISE_DIR / ".meta/config.json"
    tests_toml_path = EXERCISE_DIR / ".meta/tests.toml"
    before_path = inputs_dir / "example-before.go"
    assert before_path.is_file(), f"Missing baseline file {before_path}"

    config = json.loads(config_path.read_text(encoding="utf-8"))
    solution_rel = config["files"]["solution"][0]
    test_files = config["files"]["test"]
    example_rel = config["files"]["example"][0]
    after_path = EXERCISE_DIR / example_rel

    shutil.copy2(config_path, inputs_dir / "config.json")
    shutil.copy2(tests_toml_path, inputs_dir / "tests.toml")
    shutil.copy2(after_path, inputs_dir / "example-after.go")

    toml_data = tomllib.loads(tests_toml_path.read_text(encoding="utf-8"))
    enabled_count = sum(
        1 for entry in toml_data.values() if isinstance(entry, dict) and entry.get("include", True) is not False
    )
    assert enabled_count == 18, f"Expected 18 enabled cases, got {enabled_count}"

    before_src = before_path.read_text(encoding="utf-8")
    after_src = after_path.read_text(encoding="utf-8")
    assert before_src != after_src, "Refactored example.go has no diff from baseline"
    assert "func Sublist(l1, l2 []int) Relation" in after_src, "Public API signature changed"
    assert 'import "slices"' in after_src and "slices.Equal" in after_src, (
        "Expected scoped refactor using existing slices.Equal import"
    )
    assert "Invariant:" in after_src, "Expected exercise-specific invariant comment in refactored example.go"

    with tempfile.TemporaryDirectory(prefix="r63_t034_") as tmp:
        tmp_path = Path(tmp)

        # 1. Learner stub must still be unsolved
        stub_dir = tmp_path / "stub"
        shutil.copytree(EXERCISE_DIR, stub_dir)
        stub_res = run_cmd(["go", "test", "-count=1", "-json", "./..."], cwd=stub_dir)
        assert stub_res.returncode != 0, "Learner stub unexpectedly passed tests!"

        # 2. Check gofmt on refactored example and tests
        ref_only_dir = tmp_path / "ref_only"
        shutil.copytree(EXERCISE_DIR, ref_only_dir)
        shutil.copy2(after_path, ref_only_dir / solution_rel)
        gofmt_res = run_cmd(["gofmt", "-l", solution_rel, *test_files], cwd=ref_only_dir)
        assert gofmt_res.returncode == 0 and not gofmt_res.stdout.strip(), (
            f"gofmt failed: {gofmt_res.stdout}{gofmt_res.stderr}"
        )

        # 3. Run before and after implementations and compare all 18 case outputs
        before_run, before_passed, before_rows = collect_case_outputs(before_path, tmp_path / "before")
        after_run, after_passed, after_rows = collect_case_outputs(after_path, tmp_path / "after")

        assert len(before_run) == 18 and len(before_passed) == 18, f"Before count mismatch: {len(before_passed)}"
        assert len(after_run) == 18 and len(after_passed) == 18, f"After count mismatch: {len(after_passed)}"
        assert before_rows == after_rows, "Before and after outputs disagree!"
        assert len(after_rows) == 18, f"Expected 18 recorded case outputs, got {len(after_rows)}"

    go_ver = run_cmd(["go", "version"], cwd=ROOT).stdout.strip()
    py_ver = run_cmd([sys.executable, "--version"], cwd=ROOT).stdout.strip()
    git_ver = run_cmd(["git", "--version"], cwd=ROOT).stdout.strip()
    (EVIDENCE_DIR / "tool-versions.txt").write_text(
        f"{go_ver}\n{py_ver}\n{git_ver}\n", encoding="utf-8"
    )

    expected_results = {
        "task": "R63-T034",
        "exercise": str(EXERCISE_REL),
        "expected_stub_exit_nonzero": True,
        "expected_reference_exit_code": 0,
        "expected_executed_cases": 18,
        "expected_before_after_agreement": True,
        "public_api_unchanged": "func Sublist(l1, l2 []int) Relation",
        "new_dependencies_added": False,
    }
    actual_results = {
        "task": "R63-T034",
        "stub_exit_code": stub_res.returncode,
        "before_executed_count": len(before_run),
        "before_passed_count": len(before_passed),
        "after_executed_count": len(after_run),
        "after_passed_count": len(after_passed),
        "before_after_agree": before_rows == after_rows,
        "gofmt_clean": True,
        "case_comparisons": [
            {"description": d, "got": g, "expected": w} for d, g, w in after_rows
        ],
    }
    (EVIDENCE_DIR / "expected-results.json").write_text(
        json.dumps(expected_results, indent=2) + "\n", encoding="utf-8"
    )
    (EVIDENCE_DIR / "actual-results.json").write_text(
        json.dumps(actual_results, indent=2) + "\n", encoding="utf-8"
    )

    print(
        f"R63-T034 PASS: before={len(before_passed)}/18, after={len(after_passed)}/18, "
        f"all outputs agree, stub rc={stub_res.returncode}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
