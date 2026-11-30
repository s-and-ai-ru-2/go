#!/usr/bin/env python3
"""Automated mutation-driven regression check for R63-T043 (reverse-string)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXERCISE_REL = Path("exercises/practice/reverse-string")
EXERCISE_DIR = ROOT / EXERCISE_REL
EVIDENCE_DIR = ROOT / "work/R63-T043"

ORIGINAL_LINE = "runes := []rune(s)"
MUTANT_LINE = "runes := []byte(s)"

EXPECTED_REJECTING_TESTS = {
    "TestReverse/wide_characters": "1bed0f8a-13b0-4bd3-9d59-3d0593326fa2",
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
    example_path = EXERCISE_DIR / ".meta/example.go"
    cases_test_path = EXERCISE_DIR / "cases_test.go"
    test_path = EXERCISE_DIR / "reverse_string_test.go"

    shutil.copy2(config_path, inputs_dir / "config.json")
    shutil.copy2(tests_toml_path, inputs_dir / "tests.toml")
    shutil.copy2(example_path, inputs_dir / "example.go")
    shutil.copy2(cases_test_path, inputs_dir / "cases_test.go")
    shutil.copy2(test_path, inputs_dir / "reverse_string_test.go")

    config = json.loads(config_path.read_text(encoding="utf-8"))
    solution_rel = config["files"]["solution"][0]
    test_files = config["files"]["test"]
    example_rel = config["files"]["example"][0]

    # Validate tests.toml
    toml_data = tomllib.loads(tests_toml_path.read_text(encoding="utf-8"))
    entries = [(k, v) for k, v in toml_data.items() if isinstance(v, dict) and "description" in v]
    included = [(k, v) for k, v in entries if v.get("include", True) is not False]
    excluded = [(k, v) for k, v in entries if v.get("include", True) is False]

    assert len(entries) == 9, f"Expected 9 canonical entries, found {len(entries)}"
    assert len(included) == 7, f"Expected 7 included entries, found {len(included)}"
    assert len(excluded) == 2, f"Expected 2 excluded entries, found {len(excluded)}"

    with tempfile.TemporaryDirectory(prefix="r63_t043_") as tmp:
        tmp_path = Path(tmp)

        # 1. Learner stub must fail
        stub_dir = tmp_path / "stub"
        shutil.copytree(EXERCISE_DIR, stub_dir)
        stub_res = run_cmd(["go", "test", "-count=1", "-json", "./..."], cwd=stub_dir)
        assert stub_res.returncode != 0, "Learner stub unexpectedly passed tests!"

        # 2. Unmodified reference must pass
        ref_dir = tmp_path / "ref"
        shutil.copytree(EXERCISE_DIR, ref_dir)
        shutil.copy2(ref_dir / example_rel, ref_dir / solution_rel)

        gofmt_res = run_cmd(["gofmt", "-l", solution_rel, *test_files], cwd=ref_dir)
        assert gofmt_res.returncode == 0, f"gofmt failed: {gofmt_res.stderr}"
        assert not gofmt_res.stdout.strip(), f"Unformatted Go files: {gofmt_res.stdout}"

        ref_res = run_cmd(["go", "test", "-count=1", "-json", "./..."], cwd=ref_dir)
        assert ref_res.returncode == 0, f"Reference failed:\n{ref_res.stdout}\n{ref_res.stderr}"
        ref_run, ref_passed, ref_failed, _ = parse_go_test_json(ref_res.stdout)
        # TestReverse has 7 subtests + TestReverseMultibyte has 1 subtest = 8 subtests
        assert len(ref_run) == 8, f"Expected 8 executed subtests, got {len(ref_run)}: {ref_run}"
        assert len(ref_passed) == 8 and not ref_failed, f"Reference failures: {ref_failed}"

        # 3. Mutated reference must compile and fail wide_characters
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
        assert "TestReverse/wide_characters" in mut_failed, (
            f"Expected mutant to fail TestReverse/wide_characters, got failures: {mut_failed}"
        )
        # Verify the 6 ASCII canonical subtests still pass under the mutant
        ascii_subtests = [
            "TestReverse/an_empty_string",
            "TestReverse/a_word",
            "TestReverse/a_capitalized_word",
            "TestReverse/a_sentence_with_punctuation",
            "TestReverse/a_palindrome",
            "TestReverse/an_even-sized_word",
        ]
        for t_name in ascii_subtests:
            assert t_name in mut_passed, f"Mutant unexpectedly broke ASCII case {t_name}"

        # 4. Minimal diagnostic input verification
        minimal_test = """package reversestring

import "testing"

func TestMinimalDiagnosticReduction(t *testing.T) {
	// Single multi-byte rune test
	if got := Reverse("é"); got != "é" {
		t.Fatalf("Reverse(%q) = %q, want %q", "é", got, "é")
	}
	// Canonical wide characters test
	if got := Reverse("子猫"); got != "猫子" {
		t.Fatalf("Reverse(%q) = %q, want %q", "子猫", got, "猫子")
	}
}
"""
        ref_min_dir = tmp_path / "ref_min"
        shutil.copytree(ref_dir, ref_min_dir)
        (ref_min_dir / "minimal_reduction_test.go").write_text(minimal_test, encoding="utf-8")
        ref_min_res = run_cmd(["go", "test", "-count=1", "-run", "TestMinimalDiagnosticReduction", "./..."], cwd=ref_min_dir)
        assert ref_min_res.returncode == 0, f"Original failed minimal check: {ref_min_res.stdout}"

        mut_min_dir = tmp_path / "mut_min"
        shutil.copytree(mut_dir, mut_min_dir)
        (mut_min_dir / "minimal_reduction_test.go").write_text(minimal_test, encoding="utf-8")
        mut_min_res = run_cmd(["go", "test", "-count=1", "-run", "TestMinimalDiagnosticReduction", "./..."], cwd=mut_min_dir)
        assert mut_min_res.returncode != 0, "Mutant unexpectedly passed minimal reduction check!"

    go_ver = run_cmd(["go", "version"], cwd=ROOT).stdout.strip()
    py_ver = run_cmd([sys.executable, "--version"], cwd=ROOT).stdout.strip()
    git_ver = run_cmd(["git", "--version"], cwd=ROOT).stdout.strip()

    tool_versions_content = f"{go_ver}\n{py_ver}\n{git_ver}\n"
    (EVIDENCE_DIR / "tool-versions.txt").write_text(tool_versions_content, encoding="utf-8")
    (EVIDENCE_DIR / "tool_versions.txt").write_text(tool_versions_content, encoding="utf-8")

    expected_results = {
        "task": "R63-T043",
        "exercise": str(EXERCISE_REL),
        "mutant_original_line": ORIGINAL_LINE,
        "mutant_replaced_line": MUTANT_LINE,
        "expected_stub_exit_nonzero": True,
        "expected_reference_exit_code": 0,
        "expected_executed_subtests": 8,
        "expected_mutant_exit_nonzero": True,
        "expected_rejecting_tests": EXPECTED_REJECTING_TESTS,
        "minimal_reduced_inputs": {
            "single_multibyte_rune": {"input": "é", "expected": "é"},
            "canonical_wide_characters": {"input": "子猫", "expected": "猫子"},
        },
    }

    actual_results = {
        "task": "R63-T043",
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

    results_report = {
        "task": "R63-T043",
        "exercise": str(EXERCISE_REL),
        "tool_versions": {
            "go": go_ver,
            "python": py_ver,
            "git": git_ver,
        },
        "expected": expected_results,
        "actual": actual_results,
    }

    (EVIDENCE_DIR / "expected-results.json").write_text(
        json.dumps(expected_results, indent=2) + "\n", encoding="utf-8"
    )
    (EVIDENCE_DIR / "actual-results.json").write_text(
        json.dumps(actual_results, indent=2) + "\n", encoding="utf-8"
    )
    (EVIDENCE_DIR / "results.json").write_text(
        json.dumps(results_report, indent=2) + "\n", encoding="utf-8"
    )

    print(
        f"R63-T043 PASS: reference {len(ref_passed)}/{len(ref_run)} passed; "
        f"mutant failed {len(mut_failed)} tests ({', '.join(mut_failed)}); stub rc={stub_res.returncode}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
