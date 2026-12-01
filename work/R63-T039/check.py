#!/usr/bin/env python3
"""Verification script for R63-T039 (exercises/practice/accumulate)."""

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
EXERCISE_DIR = REPO_ROOT / "exercises/practice/accumulate"
RUNNER_PATH = REPO_ROOT / "tools/course_checks/r63-t039.py"
MAINTENANCE_DOC = REPO_ROOT / "docs/maintenance/accumulate.md"
WORK_DIR = Path(__file__).resolve().parent


FAILING_REFERENCE = """package accumulate

func Accumulate(s []string, f func(st string) string) []string {
\treturn nil
}
"""


def find_go_binary() -> str:
    for candidate in (shutil.which("go"), "/opt/homebrew/bin/go", "/usr/local/go/bin/go"):
        if candidate and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    raise RuntimeError("go binary not found in PATH or standard locations")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_runner(extra_args: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(
        [sys.executable, str(RUNNER_PATH), *extra_args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def main() -> int:
    go_bin = find_go_binary()
    config_path = EXERCISE_DIR / ".meta" / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    solution_rel = Path(config["files"]["solution"][0])
    test_rel = Path(config["files"]["test"][0])

    # Extract case descriptions from accumulate_test.go (first, middle, final)
    test_src = (EXERCISE_DIR / test_rel).read_text(encoding="utf-8")
    case_descriptions = re.findall(r'"([^"]+)",\s*\n\s*\}', test_src)
    assert len(case_descriptions) >= 3, f"Expected >= 3 cases, got {case_descriptions}"

    tracked_files = [EXERCISE_DIR / solution_rel, EXERCISE_DIR / test_rel]
    initial_hashes = {str(p.relative_to(REPO_ROOT)): sha256_file(p) for p in tracked_files}

    inputs_dir = WORK_DIR / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(config_path, inputs_dir / "config.json")

    # 1. Verify learner stub is still unsolved
    with tempfile.TemporaryDirectory(prefix="r63-t039-stub-") as tmp:
        tmp_ex = Path(tmp) / "accumulate"
        shutil.copytree(EXERCISE_DIR, tmp_ex)
        stub_proc = subprocess.run(
            [go_bin, "test", "-count=1", "./..."],
            cwd=tmp_ex,
            capture_output=True,
            text=True,
            check=False,
        )
        assert stub_proc.returncode != 0, "Expected learner stub to fail/panic, but it passed!"

    # 2. Run isolated runner with real reference
    ref_rc, ref_stdout, ref_stderr = run_runner([])
    assert ref_rc == 0, f"Isolated runner failed on real reference:\n{ref_stderr}"
    ref_summary = json.loads(ref_stdout)
    assert ref_summary["executed_go_tests"] >= 1, "Zero Go tests executed!"
    assert ref_summary["passed_go_tests"] == ref_summary["executed_go_tests"]
    hashes_after_ref = {str(p.relative_to(REPO_ROOT)): sha256_file(p) for p in tracked_files}
    assert initial_hashes == hashes_after_ref, "Learner files modified during reference run!"

    # 3. Run isolated runner with deliberately failing reference
    with tempfile.TemporaryDirectory(prefix="r63-t039-bad-") as tmp:
        bad_file = Path(tmp) / "bad_accumulate.go"
        bad_file.write_text(FAILING_REFERENCE, encoding="utf-8")
        fail_rc, fail_stdout, _fail_stderr = run_runner(["--solution", str(bad_file)])
        assert fail_rc != 0, "Isolated runner should fail on deliberately failing reference!"
        fail_summary = json.loads(fail_stdout)
    hashes_after_fail = {str(p.relative_to(REPO_ROOT)): sha256_file(p) for p in tracked_files}
    assert initial_hashes == hashes_after_fail, "Learner files modified during failing run!"

    # 4. Run isolated runner with empty test selection (zero-test run)
    zero_rc, zero_stdout, _zero_stderr = run_runner(["--run", "^NoSuchTest$"])
    assert zero_rc != 0, "Isolated runner should fail on zero-test run!"
    zero_summary = json.loads(zero_stdout)
    assert zero_summary["no_tests_to_run"] is True, f"Expected no_tests_to_run=True, got {zero_summary}"
    hashes_after_zero = {str(p.relative_to(REPO_ROOT)): sha256_file(p) for p in tracked_files}
    assert initial_hashes == hashes_after_zero, "Learner files modified during zero-test run!"

    # 5. Verify maintenance doc exists and mentions runner and tools
    doc_text = MAINTENANCE_DOC.read_text(encoding="utf-8")
    assert "tools/course_checks/r63-t039.py" in doc_text

    go_ver = subprocess.run([go_bin, "version"], capture_output=True, text=True, check=True).stdout.strip()
    py_ver = subprocess.run([sys.executable, "--version"], capture_output=True, text=True, check=True).stdout.strip()
    (WORK_DIR / "tool-versions.txt").write_text(f"{go_ver}\n{py_ver}\n", encoding="utf-8")

    expected_results = {
        "exercise": "accumulate",
        "reference_expected_rc": 0,
        "failing_reference_expected_nonzero": True,
        "zero_test_expected_nonzero": True,
        "learner_hashes_must_match": True,
    }
    actual_results = {
        "stub_rc": stub_proc.returncode,
        "reference_run": {"rc": ref_rc, **ref_summary},
        "failing_reference_run": {"rc": fail_rc, **fail_summary},
        "zero_test_run": {"rc": zero_rc, **zero_summary},
        "initial_hashes": initial_hashes,
        "final_hashes": hashes_after_zero,
        "learner_hashes_unchanged": initial_hashes == hashes_after_zero,
    }
    (WORK_DIR / "expected-results.json").write_text(json.dumps(expected_results, indent=2) + "\n", encoding="utf-8")
    (WORK_DIR / "actual-results.json").write_text(json.dumps(actual_results, indent=2) + "\n", encoding="utf-8")
    (WORK_DIR / "results.json").write_text(
        json.dumps({"status": "PASS", "expected": expected_results, "actual": actual_results}, indent=2) + "\n",
        encoding="utf-8",
    )

    print(
        f"PASS: R63-T039 verified ({ref_summary['executed_go_tests']} Go test / "
        f"{ref_summary['defined_cases_in_suite']} cases, failing & zero-test runs exited non-zero, "
        f"learner hashes unchanged)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
