#!/usr/bin/env python3
"""Verification script for R63-T040 (exercises/practice/secret-handshake)."""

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
EXERCISE_DIR = REPO_ROOT / "exercises/practice/secret-handshake"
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
    cases: list[dict[str, str]] = []
    for line in output.splitlines():
        m = re.match(r"^\s*---\s+(PASS|FAIL|SKIP):\s+(\S+)\s+\(", line)
        if m and "/" in m.group(2):
            cases.append({"status": m.group(1), "name": m.group(2)})
    return proc.returncode, output, cases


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
    assert len(enabled_descriptions) == 11, f"Expected 11 enabled cases, got {len(enabled_descriptions)}"

    learner_hashes_before = {str(solution_rel): sha256_file(EXERCISE_DIR / solution_rel)}

    inputs_dir = WORK_DIR / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(config_path, inputs_dir / "config.json")
    shutil.copy2(tests_toml_path, inputs_dir / "tests.toml")

    # 1. Verify learner stub is unsolved
    with tempfile.TemporaryDirectory(prefix="r63-t040-stub-") as tmp:
        tmp_ex = Path(tmp) / "secret-handshake"
        shutil.copytree(EXERCISE_DIR, tmp_ex)
        stub_rc, _stub_out, _ = run_go_test(go_bin, tmp_ex)
        assert stub_rc != 0, "Expected learner stub to fail/panic, but it passed!"

    # 2. Verify reference passes all 11 enabled cases
    with tempfile.TemporaryDirectory(prefix="r63-t040-ref-") as tmp:
        tmp_ex = Path(tmp) / "secret-handshake"
        shutil.copytree(EXERCISE_DIR, tmp_ex)
        shutil.copy2(tmp_ex / example_rel, tmp_ex / solution_rel)
        ref_rc, ref_out, ref_cases = run_go_test(go_bin, tmp_ex)
        assert ref_rc == 0, f"Reference tests failed (rc={ref_rc}):\n{ref_out}"
        assert len(ref_cases) == len(enabled_descriptions), (
            f"Expected {len(enabled_descriptions)} subtests, got {len(ref_cases)}"
        )
        assert all(c["status"] == "PASS" for c in ref_cases), f"Not all reference cases passed: {ref_cases}"

    # 3. Verify hints.md covers all 11 canonical descriptions and unspecified behavior note
    hints_text = hints_path.read_text(encoding="utf-8")
    for desc in enabled_descriptions:
        assert desc in hints_text, f"hints.md missing canonical case description: {desc}"
    assert "Decision Table" in hints_text, "hints.md must include a Decision Table"
    assert "Outside the Specification" in hints_text, "hints.md must separate unspecified behavior"

    learner_hashes_after = {str(solution_rel): sha256_file(EXERCISE_DIR / solution_rel)}
    assert learner_hashes_before == learner_hashes_after, "Learner stub was modified!"

    go_ver = subprocess.run([go_bin, "version"], capture_output=True, text=True, check=True).stdout.strip()
    py_ver = subprocess.run([sys.executable, "--version"], capture_output=True, text=True, check=True).stdout.strip()
    (WORK_DIR / "tool-versions.txt").write_text(f"{go_ver}\n{py_ver}\n", encoding="utf-8")

    expected_results = {
        "exercise": "secret-handshake",
        "enabled_cases": enabled_descriptions,
        "expected_case_count": len(enabled_descriptions),
        "stub_expected_nonzero_exit": True,
        "reference_expected_rc": 0,
    }
    actual_results = {
        "stub_rc": stub_rc,
        "reference_rc": ref_rc,
        "reference_cases": ref_cases,
        "learner_hashes_unchanged": learner_hashes_before == learner_hashes_after,
    }
    (WORK_DIR / "expected-results.json").write_text(json.dumps(expected_results, indent=2) + "\n", encoding="utf-8")
    (WORK_DIR / "actual-results.json").write_text(json.dumps(actual_results, indent=2) + "\n", encoding="utf-8")
    (WORK_DIR / "results.json").write_text(
        json.dumps({"status": "PASS", "expected": expected_results, "actual": actual_results}, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"PASS: R63-T040 verified ({len(ref_cases)} reference cases, decision table complete, stub unsolved)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
