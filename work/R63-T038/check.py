#!/usr/bin/env python3
"""Verification script for R63-T038 (exercises/practice/octal)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises/practice/octal"
CHECKER_PATH = REPO_ROOT / "tools/course_checks/r63-t038.py"
MAINTENANCE_DOC = REPO_ROOT / "docs/maintenance/octal.md"
WORK_DIR = Path(__file__).resolve().parent


def find_go_binary() -> str:
    for candidate in (shutil.which("go"), "/opt/homebrew/bin/go", "/usr/local/go/bin/go"):
        if candidate and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    raise RuntimeError("go binary not found in PATH or standard locations")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_go_test(go_bin: str, module_dir: Path) -> tuple[int, str, list[dict[str, str]]]:
    proc = subprocess.run(
        [go_bin, "test", "-v", "-count=1", "./..."],
        cwd=module_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    output = proc.stdout + proc.stderr
    tests: list[dict[str, str]] = []
    for line in output.splitlines():
        m = re.match(r"^\s*---\s+(PASS|FAIL|SKIP):\s+(\S+)\s+\(", line)
        if m:
            tests.append({"status": m.group(1), "name": m.group(2)})
    return proc.returncode, output, tests


def run_checker(exercise_dir: Path, config_path: Path | None = None) -> tuple[int, str]:
    cmd = [sys.executable, str(CHECKER_PATH), "--exercise-dir", str(exercise_dir)]
    if config_path is not None:
        cmd.extend(["--config", str(config_path)])
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    return proc.returncode, proc.stdout + proc.stderr


def main() -> int:
    go_bin = find_go_binary()
    config_path = EXERCISE_DIR / ".meta" / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    solution_rel = Path(config["files"]["solution"][0])
    example_rel = Path(config["files"]["example"][0])
    test_rel = Path(config["files"]["test"][0])

    # Extract testCases entries from octal_test.go to verify first, middle, final cases
    test_src = (EXERCISE_DIR / test_rel).read_text(encoding="utf-8")
    case_inputs = re.findall(r'\{\s*"([^"]+)"\s*,', test_src)
    assert len(case_inputs) == 5, f"Expected 5 testCases in octal_test.go, got {len(case_inputs)}"
    named_cases = [case_inputs[0], case_inputs[len(case_inputs) // 2], case_inputs[-1]]

    learner_hashes_before = {str(solution_rel): sha256_file(EXERCISE_DIR / solution_rel)}

    inputs_dir = WORK_DIR / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(config_path, inputs_dir / "config.json")

    # 1. Real metadata must pass
    real_rc, real_out = run_checker(EXERCISE_DIR)
    assert real_rc == 0, f"Real config.json failed checker:\n{real_out}"

    # 2. Three deliberately invalid metadata fixtures must fail for the intended reasons
    fixture_results: dict[str, dict[str, object]] = {}
    with tempfile.TemporaryDirectory(prefix="r63-t038-fixtures-") as tmp:
        tmp_root = Path(tmp)
        tmp_ex = tmp_root / "octal"
        shutil.copytree(EXERCISE_DIR, tmp_ex)

        # Fixture A: missing reference (example)
        bad_ref = json.loads(config_path.read_text(encoding="utf-8"))
        bad_ref["files"]["example"] = [".meta/missing_example.go"]
        bad_ref_path = tmp_root / "missing_ref.json"
        bad_ref_path.write_text(json.dumps(bad_ref), encoding="utf-8")
        rc, out = run_checker(tmp_ex, bad_ref_path)
        assert rc != 0 and "does not exist" in out, f"missing-reference fixture did not fail as expected: {out}"
        fixture_results["missing_reference"] = {"rc": rc, "message": out.strip()}

        # Fixture B: missing test
        bad_test = json.loads(config_path.read_text(encoding="utf-8"))
        bad_test["files"]["test"] = ["missing_test.go"]
        bad_test_path = tmp_root / "missing_test.json"
        bad_test_path.write_text(json.dumps(bad_test), encoding="utf-8")
        rc, out = run_checker(tmp_ex, bad_test_path)
        assert rc != 0 and "does not exist" in out, f"missing-test fixture did not fail as expected: {out}"
        fixture_results["missing_test"] = {"rc": rc, "message": out.strip()}

        # Fixture C: outside-exercise path (parent traversal)
        bad_escape = json.loads(config_path.read_text(encoding="utf-8"))
        bad_escape["files"]["solution"] = ["../two-fer/two_fer.go"]
        bad_escape_path = tmp_root / "outside_exercise.json"
        bad_escape_path.write_text(json.dumps(bad_escape), encoding="utf-8")
        rc, out = run_checker(tmp_ex, bad_escape_path)
        assert rc != 0 and "Parent traversal" in out, f"outside-exercise fixture did not fail as expected: {out}"
        fixture_results["outside_exercise"] = {"rc": rc, "message": out.strip()}

    # 3. Verify learner stub is unsolved
    with tempfile.TemporaryDirectory(prefix="r63-t038-stub-") as tmp:
        tmp_ex = Path(tmp) / "octal"
        shutil.copytree(EXERCISE_DIR, tmp_ex)
        stub_rc, _stub_out, _ = run_go_test(go_bin, tmp_ex)
        assert stub_rc != 0, "Expected learner stub to fail, but it passed!"

    # 4. Verify reference passes all cases in an isolated temporary copy
    with tempfile.TemporaryDirectory(prefix="r63-t038-ref-") as tmp:
        tmp_ex = Path(tmp) / "octal"
        shutil.copytree(EXERCISE_DIR, tmp_ex)
        shutil.copy2(tmp_ex / example_rel, tmp_ex / solution_rel)
        ref_rc, ref_out, ref_tests = run_go_test(go_bin, tmp_ex)
        assert ref_rc == 0, f"Reference tests failed (rc={ref_rc}):\n{ref_out}"
        assert len(ref_tests) >= 1, "Zero tests executed!"
        assert all(t["status"] == "PASS" for t in ref_tests), f"Not all tests passed: {ref_tests}"

    # 5. Verify maintenance doc names real paths
    doc_text = MAINTENANCE_DOC.read_text(encoding="utf-8")
    for required in ("octal.go", "octal_test.go", ".meta/example.go", ".meta/config.json"):
        assert required in doc_text, f"Maintenance doc missing '{required}'"

    learner_hashes_after = {str(solution_rel): sha256_file(EXERCISE_DIR / solution_rel)}
    assert learner_hashes_before == learner_hashes_after, "Learner stub was modified!"

    go_ver = subprocess.run([go_bin, "version"], capture_output=True, text=True, check=True).stdout.strip()
    py_ver = subprocess.run([sys.executable, "--version"], capture_output=True, text=True, check=True).stdout.strip()
    (WORK_DIR / "tool-versions.txt").write_text(f"{go_ver}\n{py_ver}\n", encoding="utf-8")

    expected_results = {
        "exercise": "octal",
        "named_cases_first_middle_final": named_cases,
        "expected_test_cases_count": len(case_inputs),
        "real_config_expected_rc": 0,
        "invalid_fixtures_expected_nonzero": ["missing_reference", "missing_test", "outside_exercise"],
    }
    actual_results = {
        "real_config_rc": real_rc,
        "fixture_results": fixture_results,
        "stub_rc": stub_rc,
        "reference_rc": ref_rc,
        "reference_go_tests": ref_tests,
        "executed_test_cases_count": len(case_inputs),
        "learner_hashes_unchanged": learner_hashes_before == learner_hashes_after,
    }
    (WORK_DIR / "expected-results.json").write_text(json.dumps(expected_results, indent=2) + "\n", encoding="utf-8")
    (WORK_DIR / "actual-results.json").write_text(json.dumps(actual_results, indent=2) + "\n", encoding="utf-8")
    (WORK_DIR / "results.json").write_text(
        json.dumps({"status": "PASS", "expected": expected_results, "actual": actual_results}, indent=2) + "\n",
        encoding="utf-8",
    )

    print(
        f"PASS: R63-T038 verified ({len(case_inputs)} testCases in {len(ref_tests)} Go test, "
        f"real config passed, 3 invalid fixtures failed as intended)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
