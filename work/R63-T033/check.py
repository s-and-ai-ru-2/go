#!/usr/bin/env python3
"""Automated mutation-driven regression check for R63-T033 (bob)."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXERCISE_REL = Path("exercises/practice/bob")
EXERCISE_DIR = ROOT / EXERCISE_REL
EVIDENCE_DIR = ROOT / "work/R63-T033"

ORIGINAL_LINE = "return strings.ToUpper(remark) == remark && strings.ToLower(remark) != strings.ToUpper(remark)"
MUTANT_LINE = "return strings.ToUpper(remark) == remark"

EXPECTED_REJECTING_TESTS = {
    "TestHey/question_with_no_letters": "bb0011c5-cd52-4a5b-8bfb-a87b6283b0e2",
    "TestHey/non-letters_with_question": "9bfc677d-ea3a-45f2-be44-35bc8fa3753e",
    "TestHey/no_letters": "f7bc4b92-bdff-421e-a238-ae97f230ccac",
}


def run_cmd(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, check=False)


def parse_go_test_json(stdout: str) -> tuple[list[str], list[str], list[str], dict[str, str]]:
    run_subtests: list[str] = []
    passed: list[str] = []
    failed: list[str] = []
    outputs: dict[str, list[str]] = {}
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
        if action == "output":
            outputs.setdefault(test_name, []).append(ev.get("Output", ""))
        elif action == "run" and "/" in test_name:
            run_subtests.append(test_name)
        elif action == "pass" and "/" in test_name:
            passed.append(test_name)
        elif action == "fail" and "/" in test_name:
            failed.append(test_name)
    return run_subtests, passed, failed, {k: "".join(v) for k, v in outputs.items()}


def main() -> int:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    inputs_dir = EVIDENCE_DIR / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)

    config_path = EXERCISE_DIR / ".meta/config.json"
    tests_toml_path = EXERCISE_DIR / ".meta/tests.toml"
    hints_path = EXERCISE_DIR / ".docs/hints.md"

    config = json.loads(config_path.read_text(encoding="utf-8"))
    solution_rel = config["files"]["solution"][0]
    test_files = config["files"]["test"]
    example_rel = config["files"]["example"][0]

    shutil.copy2(config_path, inputs_dir / "config.json")
    shutil.copy2(tests_toml_path, inputs_dir / "tests.toml")
    shutil.copy2(EXERCISE_DIR / example_rel, inputs_dir / "example.go")

    toml_data = tomllib.loads(tests_toml_path.read_text(encoding="utf-8"))
    enabled_count = sum(
        1 for entry in toml_data.values() if isinstance(entry, dict) and entry.get("include", True) is not False
    )
    assert enabled_count == 26, f"Expected 26 enabled canonical cases, found {enabled_count}"
    assert hints_path.is_file(), "Missing exercises/practice/bob/.docs/hints.md"
    hints_text = hints_path.read_text(encoding="utf-8")
    assert "4?" in hints_text and "strings.ToUpper" in hints_text, (
        "hints.md must explain the ToUpper pitfall and provide a small diagnostic input"
    )

    with tempfile.TemporaryDirectory(prefix="r63_t033_") as tmp:
        tmp_path = Path(tmp)

        # 1. Stub must still fail
        stub_dir = tmp_path / "stub"
        shutil.copytree(EXERCISE_DIR, stub_dir)
        stub_res = run_cmd(["go", "test", "-count=1", "-json", "./..."], cwd=stub_dir)
        assert stub_res.returncode != 0, "Learner stub unexpectedly passed tests!"

        # 2. Original reference must pass all 26 cases
        ref_dir = tmp_path / "reference"
        shutil.copytree(EXERCISE_DIR, ref_dir)
        shutil.copy2(ref_dir / example_rel, ref_dir / solution_rel)

        gofmt_res = run_cmd(["gofmt", "-l", solution_rel, *test_files], cwd=ref_dir)
        assert gofmt_res.returncode == 0 and not gofmt_res.stdout.strip(), (
            f"gofmt check failed: {gofmt_res.stdout}{gofmt_res.stderr}"
        )

        ref_res = run_cmd(["go", "test", "-count=1", "-json", "./..."], cwd=ref_dir)
        assert ref_res.returncode == 0, f"Reference failed:\n{ref_res.stdout}\n{ref_res.stderr}"
        ref_run, ref_passed, ref_failed, _ = parse_go_test_json(ref_res.stdout)
        assert len(ref_run) == 26, f"Expected 26 executed cases, got {len(ref_run)}"
        assert len(ref_passed) == 26 and not ref_failed, f"Reference failures: {ref_failed}"

        # 3. Mutant must compile and fail specifically the expected non-letter cases
        mut_dir = tmp_path / "mutant"
        shutil.copytree(EXERCISE_DIR, mut_dir)
        example_src = (mut_dir / example_rel).read_text(encoding="utf-8")
        assert ORIGINAL_LINE in example_src, "Expected line not found in .meta/example.go"
        mut_src = example_src.replace(ORIGINAL_LINE, MUTANT_LINE, 1)
        assert mut_src != example_src, "Mutant did not modify reference code"
        (mut_dir / solution_rel).write_text(mut_src, encoding="utf-8")

        mut_res = run_cmd(["go", "test", "-count=1", "-json", "./..."], cwd=mut_dir)
        assert mut_res.returncode != 0, "Mutant unexpectedly passed all tests!"
        mut_run, mut_passed, mut_failed, mut_outputs = parse_go_test_json(mut_res.stdout)
        assert len(mut_run) == 26, f"Expected 26 executed cases for mutant, got {len(mut_run)}"
        assert set(mut_failed) == set(EXPECTED_REJECTING_TESTS.keys()), (
            f"Expected mutant failures {sorted(EXPECTED_REJECTING_TESTS)}, got {sorted(mut_failed)}"
        )

        # 4. Minimal diagnostic input check (1-char "?" and "1") in scratch test
        minimal_test = """package bob

import "testing"

func TestMinimalReduction(t *testing.T) {
	if got := Hey("?"); got != "Sure." {
		t.Fatalf("Hey(%q) = %q, want %q", "?", got, "Sure.")
	}
	if got := Hey("1"); got != "Whatever." {
		t.Fatalf("Hey(%q) = %q, want %q", "1", got, "Whatever.")
	}
}
"""
        ref_min_dir = tmp_path / "ref_min"
        shutil.copytree(ref_dir, ref_min_dir)
        (ref_min_dir / "minimal_reduction_test.go").write_text(minimal_test, encoding="utf-8")
        ref_min_res = run_cmd(["go", "test", "-count=1", "-run", "TestMinimalReduction", "./..."], cwd=ref_min_dir)
        assert ref_min_res.returncode == 0, f"Original failed minimal check: {ref_min_res.stdout}"

        mut_min_dir = tmp_path / "mut_min"
        shutil.copytree(mut_dir, mut_min_dir)
        (mut_min_dir / "minimal_reduction_test.go").write_text(minimal_test, encoding="utf-8")
        mut_min_res = run_cmd(["go", "test", "-count=1", "-run", "TestMinimalReduction", "./..."], cwd=mut_min_dir)
        assert mut_min_res.returncode != 0, "Mutant unexpectedly passed minimal reduction check!"

    go_ver = run_cmd(["go", "version"], cwd=ROOT).stdout.strip()
    py_ver = run_cmd([sys.executable, "--version"], cwd=ROOT).stdout.strip()
    git_ver = run_cmd(["git", "--version"], cwd=ROOT).stdout.strip()
    (EVIDENCE_DIR / "tool-versions.txt").write_text(
        f"{go_ver}\n{py_ver}\n{git_ver}\n", encoding="utf-8"
    )

    expected_results = {
        "task": "R63-T033",
        "exercise": str(EXERCISE_REL),
        "mutant_original_line": ORIGINAL_LINE,
        "mutant_replaced_line": MUTANT_LINE,
        "expected_stub_exit_nonzero": True,
        "expected_reference_exit_code": 0,
        "expected_executed_cases": 26,
        "expected_mutant_exit_nonzero": True,
        "expected_rejecting_tests": EXPECTED_REJECTING_TESTS,
        "minimal_reduced_inputs": {
            "question_without_letters": {"input": "?", "expected": "Sure."},
            "statement_without_letters": {"input": "1", "expected": "Whatever."},
        },
    }
    actual_results = {
        "task": "R63-T033",
        "stub_exit_code": stub_res.returncode,
        "reference_exit_code": ref_res.returncode,
        "reference_executed_count": len(ref_run),
        "reference_passed_count": len(ref_passed),
        "mutant_exit_code": mut_res.returncode,
        "mutant_executed_count": len(mut_run),
        "mutant_passed_count": len(mut_passed),
        "mutant_failed_tests": mut_failed,
        "mutant_failure_outputs": {name: mut_outputs.get(name, "") for name in mut_failed},
        "minimal_reduction_reference_rc": ref_min_res.returncode,
        "minimal_reduction_mutant_rc": mut_min_res.returncode,
        "gofmt_clean": True,
    }
    (EVIDENCE_DIR / "expected-results.json").write_text(
        json.dumps(expected_results, indent=2) + "\n", encoding="utf-8"
    )
    (EVIDENCE_DIR / "actual-results.json").write_text(
        json.dumps(actual_results, indent=2) + "\n", encoding="utf-8"
    )

    print(
        f"R63-T033 PASS: reference {len(ref_passed)}/{len(ref_run)} passed; "
        f"mutant failed {len(mut_failed)}/26 ({', '.join(mut_failed)}); stub rc={stub_res.returncode}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
