#!/usr/bin/env python3
"""Verification script for R63-T037 (exercises/practice/etl)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises/practice/etl"
WORK_DIR = Path(__file__).resolve().parent


VALID_MICRO_EXAMPLE = """package main

import "fmt"

func main() {
\tout := make(map[string]int)
\tout["a"] = 1
\tfmt.Println(len(out), out["a"], out["missing"])
}
"""

PITFALL_MICRO_EXAMPLE = """package main

import "fmt"

func main() {
\tvar out map[string]int // zero value is nil
\tfmt.Println("read missing key:", out["a"])
\tout["a"] = 1 // panics: assignment to entry in nil map
}
"""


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
    cases: list[dict[str, str]] = []
    for line in output.splitlines():
        m = re.match(r"^\s*---\s+(PASS|FAIL|SKIP):\s+(\S+)\s+\(", line)
        if m and "/" in m.group(2):
            cases.append({"status": m.group(1), "name": m.group(2)})
    return proc.returncode, output, cases


def run_snippet(go_bin: str, code: str) -> tuple[int, str, str]:
    with tempfile.TemporaryDirectory(prefix="r63-t037-snip-") as tmp:
        tmp_dir = Path(tmp)
        (tmp_dir / "go.mod").write_text("module snippet\n\ngo 1.21\n", encoding="utf-8")
        (tmp_dir / "main.go").write_text(code, encoding="utf-8")
        proc = subprocess.run(
            [go_bin, "run", "."],
            cwd=tmp_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        return proc.returncode, proc.stdout, proc.stderr


def main() -> int:
    go_bin = find_go_binary()
    config_path = EXERCISE_DIR / ".meta" / "config.json"
    tests_toml_path = EXERCISE_DIR / ".meta" / "tests.toml"
    hints_path = EXERCISE_DIR / ".docs" / "hints.md"

    config = json.loads(config_path.read_text(encoding="utf-8"))
    solution_rel = Path(config["files"]["solution"][0])
    example_rel = Path(config["files"]["example"][0])
    test_rels = [Path(p) for p in config["files"]["test"]]

    for p in [solution_rel, example_rel, *test_rels]:
        if not (EXERCISE_DIR / p).is_file():
            raise AssertionError(f"Configured file missing: {EXERCISE_DIR / p}")

    toml_data = tomllib.loads(tests_toml_path.read_text(encoding="utf-8"))
    enabled_descriptions = [
        entry["description"]
        for entry in toml_data.values()
        if isinstance(entry, dict) and entry.get("include", True) is not False and "description" in entry
    ]
    assert len(enabled_descriptions) == 4, f"Expected 4 enabled cases, got {len(enabled_descriptions)}"

    learner_hashes_before = {str(solution_rel): sha256_file(EXERCISE_DIR / solution_rel)}

    inputs_dir = WORK_DIR / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(config_path, inputs_dir / "config.json")
    shutil.copy2(tests_toml_path, inputs_dir / "tests.toml")

    # 1. Verify learner stub is unsolved (panics)
    with tempfile.TemporaryDirectory(prefix="r63-t037-stub-") as tmp:
        tmp_ex = Path(tmp) / "etl"
        shutil.copytree(EXERCISE_DIR, tmp_ex)
        stub_rc, stub_out, _ = run_go_test(go_bin, tmp_ex)
        assert stub_rc != 0, "Expected learner stub to fail/panic, but it passed!"

    # 2. Verify reference implementation passes all enabled cases
    with tempfile.TemporaryDirectory(prefix="r63-t037-ref-") as tmp:
        tmp_ex = Path(tmp) / "etl"
        shutil.copytree(EXERCISE_DIR, tmp_ex)
        shutil.copy2(tmp_ex / example_rel, tmp_ex / solution_rel)
        ref_rc, ref_out, ref_cases = run_go_test(go_bin, tmp_ex)
        assert ref_rc == 0, f"Reference tests failed (rc={ref_rc}):\n{ref_out}"
        assert len(ref_cases) == len(enabled_descriptions), (
            f"Expected {len(enabled_descriptions)} subtests, got {len(ref_cases)}"
        )
        assert all(c["status"] == "PASS" for c in ref_cases), f"Not all reference cases passed: {ref_cases}"

    # 3. Run both micro-examples and assert their exact outputs
    valid_rc, valid_stdout, valid_stderr = run_snippet(go_bin, VALID_MICRO_EXAMPLE)
    assert valid_rc == 0, f"Valid micro-example failed: {valid_stderr}"
    assert valid_stdout.strip() == "1 1 0", f"Unexpected valid micro-example stdout: {valid_stdout!r}"

    pitfall_rc, pitfall_stdout, pitfall_stderr = run_snippet(go_bin, PITFALL_MICRO_EXAMPLE)
    assert pitfall_rc != 0, "Pitfall micro-example should panic and exit non-zero!"
    assert "read missing key: 0" in pitfall_stdout, f"Unexpected pitfall stdout: {pitfall_stdout!r}"
    assert "assignment to entry in nil map" in pitfall_stderr, f"Unexpected pitfall stderr: {pitfall_stderr!r}"

    # 4. Verify hints.md contains both micro-examples, expected outputs, and reference link
    hints_text = hints_path.read_text(encoding="utf-8")
    assert "1 1 0" in hints_text, "hints.md must include expected output '1 1 0'"
    assert "assignment to entry in nil map" in hints_text, "hints.md must include expected panic message"
    assert "https://go.dev/ref/spec#The_zero_value" in hints_text, "hints.md must link to Go zero value spec"

    # 5. Verify learner file was not modified
    learner_hashes_after = {str(solution_rel): sha256_file(EXERCISE_DIR / solution_rel)}
    assert learner_hashes_before == learner_hashes_after, "Learner stub was modified!"

    go_ver = subprocess.run([go_bin, "version"], capture_output=True, text=True, check=True).stdout.strip()
    py_ver = subprocess.run([sys.executable, "--version"], capture_output=True, text=True, check=True).stdout.strip()
    (WORK_DIR / "tool-versions.txt").write_text(f"{go_ver}\n{py_ver}\n", encoding="utf-8")

    expected_results = {
        "exercise": "etl",
        "enabled_cases": enabled_descriptions,
        "expected_case_count": len(enabled_descriptions),
        "valid_micro_example_stdout": "1 1 0",
        "pitfall_micro_example_stdout": "read missing key: 0",
        "pitfall_micro_example_stderr_contains": "assignment to entry in nil map",
    }
    actual_results = {
        "stub_rc": stub_rc,
        "reference_rc": ref_rc,
        "reference_cases": ref_cases,
        "valid_micro_example": {"rc": valid_rc, "stdout": valid_stdout.strip()},
        "pitfall_micro_example": {
            "rc": pitfall_rc,
            "stdout": pitfall_stdout.strip(),
            "stderr_first_line": pitfall_stderr.strip().splitlines()[0] if pitfall_stderr.strip() else "",
        },
        "learner_hashes_unchanged": learner_hashes_before == learner_hashes_after,
    }
    (WORK_DIR / "expected-results.json").write_text(json.dumps(expected_results, indent=2) + "\n", encoding="utf-8")
    (WORK_DIR / "actual-results.json").write_text(json.dumps(actual_results, indent=2) + "\n", encoding="utf-8")
    (WORK_DIR / "results.json").write_text(
        json.dumps({"status": "PASS", "expected": expected_results, "actual": actual_results}, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"PASS: R63-T037 verified ({len(ref_cases)} reference cases, 2 micro-examples, stub unsolved)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
