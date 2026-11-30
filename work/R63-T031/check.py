#!/usr/bin/env python3
"""Automated verification for R63-T031 (circular-buffer canonical case decisions)."""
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
EXERCISE_REL = Path("exercises/practice/circular-buffer")
EXERCISE_DIR = ROOT / EXERCISE_REL
EVIDENCE_DIR = ROOT / "work/R63-T031"

TARGET_UUIDS = {
    "28268ed4-4ff3-45f3-820e-895b44d53dfa": "reading_empty_buffer_should_fail",
    "2e6db04a-58a1-425d-ade8-ac30b5f318f3": "can_read_an_item_just_written",
    "90741fe8-a448-45ce-be2b-de009a24c144": "each_item_may_only_be_read_once",
}


def run_cmd(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, check=False)


def parse_go_test_json(stdout: str) -> tuple[list[str], list[str], list[str]]:
    passed: list[str] = []
    failed: list[str] = []
    subtests_run: list[str] = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        test_name = event.get("Test")
        action = event.get("Action")
        if not test_name:
            continue
        if action == "run" and "/" in test_name:
            subtests_run.append(test_name)
        elif action == "pass" and "/" in test_name:
            passed.append(test_name)
        elif action == "fail" and "/" in test_name:
            failed.append(test_name)
    return subtests_run, passed, failed


def main() -> int:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    inputs_dir = EVIDENCE_DIR / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)

    config_path = EXERCISE_DIR / ".meta/config.json"
    tests_toml_path = EXERCISE_DIR / ".meta/tests.toml"
    cases_test_path = EXERCISE_DIR / "cases_test.go"

    config = json.loads(config_path.read_text(encoding="utf-8"))
    solution_files = config["files"]["solution"]
    test_files = config["files"]["test"]
    example_files = config["files"]["example"]

    assert len(solution_files) == 1, f"Expected 1 solution file, got {solution_files}"
    assert len(example_files) == 1, f"Expected 1 example file, got {example_files}"
    solution_rel = solution_files[0]
    example_rel = example_files[0]

    shutil.copy2(config_path, inputs_dir / "config.json")
    shutil.copy2(tests_toml_path, inputs_dir / "tests.toml")

    # 1. Parse and validate tests.toml
    toml_data = tomllib.loads(tests_toml_path.read_text(encoding="utf-8"))
    total_entries = len(toml_data)
    included = [
        (uuid, entry)
        for uuid, entry in toml_data.items()
        if isinstance(entry, dict) and entry.get("include", True) is not False
    ]
    excluded = [
        (uuid, entry)
        for uuid, entry in toml_data.items()
        if isinstance(entry, dict) and entry.get("include", True) is False
    ]

    assert total_entries == 14, f"Expected 14 canonical entries, found {total_entries}"
    assert len(included) == 14, f"Expected 14 included entries, found {len(included)}"
    assert len(excluded) == 0, f"Expected 0 excluded entries, found {len(excluded)}"

    cases_text = cases_test_path.read_text(encoding="utf-8")
    case_descriptions = set(re.findall(r'description:\s*"([^"]+)"', cases_text))

    for uuid, expected_subtest in TARGET_UUIDS.items():
        assert uuid in toml_data, f"Missing target UUID {uuid}"
        entry = toml_data[uuid]
        comment = entry.get("comment", "").strip()
        assert comment, f"UUID {uuid} must have a non-empty 'comment' rationale"
        assert any(
            op in comment for op in ("ReadByte", "WriteByte", "NewBuffer", "Overwrite", "Reset")
        ), f"UUID {uuid} comment must cite the relevant Go operation"
        desc = entry["description"]
        assert desc in case_descriptions, f"Description {desc!r} missing from cases_test.go"

    for uuid, entry in included:
        desc = entry["description"]
        assert desc in case_descriptions, f"Included case {uuid} ({desc!r}) missing from cases_test.go"

    # 2. Verify learner stub is still unsolved & reference passes in isolated temp dirs
    with tempfile.TemporaryDirectory(prefix="r63_t031_") as tmp:
        tmp_path = Path(tmp)

        stub_dir = tmp_path / "stub_copy"
        shutil.copytree(EXERCISE_DIR, stub_dir)
        stub_res = run_cmd(["go", "test", "-count=1", "-json", "./..."], cwd=stub_dir)
        assert stub_res.returncode != 0, "Learner stub unexpectedly passed tests!"

        ref_dir = tmp_path / "ref_copy"
        shutil.copytree(EXERCISE_DIR, ref_dir)
        for tf in test_files:
            assert (ref_dir / tf).exists(), f"Missing test file {tf} in scratch copy"
        shutil.copy2(ref_dir / example_rel, ref_dir / solution_rel)

        gofmt_res = run_cmd(["gofmt", "-l", solution_rel, *test_files], cwd=ref_dir)
        assert gofmt_res.returncode == 0, f"gofmt failed: {gofmt_res.stderr}"
        assert not gofmt_res.stdout.strip(), f"Unformatted Go files: {gofmt_res.stdout}"

        ref_res = run_cmd(["go", "test", "-count=1", "-json", "./..."], cwd=ref_dir)
        if ref_res.returncode != 0:
            raise AssertionError(
                f"go test failed with rc={ref_res.returncode}\nSTDOUT:\n{ref_res.stdout}\nSTDERR:\n{ref_res.stderr}"
            )

        subtests_run, passed, failed = parse_go_test_json(ref_res.stdout)
        assert len(subtests_run) == 14, f"Expected 14 executed test cases, got {len(subtests_run)}: {subtests_run}"
        assert not failed, f"Failed test cases: {failed}"
        assert len(passed) == 14, f"Expected 14 passing test cases, got {len(passed)}"

        for uuid, suffix in TARGET_UUIDS.items():
            full_name = f"TestRun/{suffix}"
            assert full_name in passed, f"Target case {full_name} ({uuid}) did not pass"

    # 3. Record tool versions and expected vs actual results
    go_ver = run_cmd(["go", "version"], cwd=ROOT).stdout.strip()
    py_ver = run_cmd([sys.executable, "--version"], cwd=ROOT).stdout.strip()
    git_ver = run_cmd(["git", "--version"], cwd=ROOT).stdout.strip()
    (EVIDENCE_DIR / "tool-versions.txt").write_text(
        f"{go_ver}\n{py_ver}\n{git_ver}\n", encoding="utf-8"
    )

    expected_results = {
        "task": "R63-T031",
        "exercise": str(EXERCISE_REL),
        "counts_before": {"total": 14, "included": 14, "excluded": 0},
        "counts_after": {"total": 14, "included": 14, "excluded": 0},
        "target_uuids": {
            uuid: f"TestRun/{suffix}" for uuid, suffix in TARGET_UUIDS.items()
        },
        "expected_stub_exit_nonzero": True,
        "expected_reference_exit_code": 0,
        "expected_executed_cases": 14,
    }
    actual_results = {
        "task": "R63-T031",
        "counts_after": {
            "total": total_entries,
            "included": len(included),
            "excluded": len(excluded),
        },
        "stub_exit_code": stub_res.returncode,
        "reference_exit_code": ref_res.returncode,
        "executed_cases_count": len(subtests_run),
        "passed_cases": passed,
        "failed_cases": failed,
        "target_uuid_rationales": {
            uuid: toml_data[uuid]["comment"] for uuid in TARGET_UUIDS
        },
        "gofmt_clean": True,
    }
    (EVIDENCE_DIR / "expected-results.json").write_text(
        json.dumps(expected_results, indent=2) + "\n", encoding="utf-8"
    )
    (EVIDENCE_DIR / "actual-results.json").write_text(
        json.dumps(actual_results, indent=2) + "\n", encoding="utf-8"
    )

    print(
        f"R63-T031 PASS: {len(passed)}/{len(subtests_run)} cases passed against reference; "
        f"stub rc={stub_res.returncode}; counts=({len(included)} included, {len(excluded)} excluded)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
