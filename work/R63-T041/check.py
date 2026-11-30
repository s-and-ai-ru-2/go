#!/usr/bin/env python3
"""Automated verification for R63-T041 (perfect-numbers canonical case decisions)."""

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
EXERCISE_REL = Path("exercises/practice/perfect-numbers")
EXERCISE_DIR = ROOT / EXERCISE_REL
EVIDENCE_DIR = ROOT / "work/R63-T041"

TARGET_UUIDS = {
    "163e8e86-7bfd-4ee2-bd68-d083dc3381a3": "Smallest_perfect_number_is_classified_correctly",
    "169a7854-0431-4ae0-9815-c3b6d967436d": "Medium_perfect_number_is_classified_correctly",
    "ee3627c4-7b36-4245-ba7c-8727d585f402": "Large_perfect_number_is_classified_correctly",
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

    if not config_path.exists():
        print(f"Missing config.json at {config_path}", file=sys.stderr)
        return 1
    if not tests_toml_path.exists():
        print(f"Missing tests.toml at {tests_toml_path}", file=sys.stderr)
        return 1

    shutil.copy2(config_path, inputs_dir / "config.json")
    shutil.copy2(tests_toml_path, inputs_dir / "tests.toml")

    config = json.loads(config_path.read_text(encoding="utf-8"))
    solution_files = config.get("files", {}).get("solution", [])
    test_files = config.get("files", {}).get("test", [])
    example_files = config.get("files", {}).get("example", [])

    assert solution_files, "No solution files configured in .meta/config.json"
    assert test_files, "No test files configured in .meta/config.json"
    assert example_files, "No example files configured in .meta/config.json"

    solution_rel = solution_files[0]
    example_rel = example_files[0]

    # 1. Parse and validate tests.toml
    toml_text = tests_toml_path.read_text(encoding="utf-8")
    toml_data = tomllib.loads(toml_text)

    entries = [(k, v) for k, v in toml_data.items() if isinstance(v, dict) and "description" in v]
    total_entries = len(entries)
    included = [(k, v) for k, v in entries if v.get("include", True) is not False]
    excluded = [(k, v) for k, v in entries if v.get("include", True) is False]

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
            op in comment for op in ("Classify", "int64", "ClassificationPerfect", "sum")
        ), f"UUID {uuid} comment must cite the relevant Go operation or behavior"
        desc = entry["description"]
        leaf_desc = desc.split(" -> ")[-1]
        assert leaf_desc in case_descriptions, f"Leaf description {leaf_desc!r} missing from cases_test.go"

    for uuid, entry in included:
        desc = entry["description"]
        leaf_desc = desc.split(" -> ")[-1]
        assert leaf_desc in case_descriptions, f"Included case {uuid} ({leaf_desc!r}) missing from cases_test.go"

    # 2. Verify learner stub fails & reference passes in isolated temporary copies
    with tempfile.TemporaryDirectory(prefix="r63_t041_") as tmp:
        tmp_path = Path(tmp)

        # Learner stub test
        stub_dir = tmp_path / "stub_copy"
        shutil.copytree(EXERCISE_DIR, stub_dir, symlinks=True)
        stub_res = run_cmd(["go", "test", "-count=1", "-json", "./..."], cwd=stub_dir)
        assert stub_res.returncode != 0, "Learner stub unexpectedly passed tests; it must remain unsolved!"

        # Reference solution test
        ref_dir = tmp_path / "ref_copy"
        shutil.copytree(EXERCISE_DIR, ref_dir, symlinks=True)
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
        assert len(subtests_run) == 14, f"Expected 14 executed canonical cases, got {len(subtests_run)}: {subtests_run}"
        assert not failed, f"Failed test cases: {failed}"
        assert len(passed) == 14, f"Expected 14 passing canonical cases, got {len(passed)}"

        for uuid, suffix in TARGET_UUIDS.items():
            full_name = f"TestClassifiesCorrectly/{suffix}"
            assert full_name in passed, f"Target case {full_name} ({uuid}) did not pass"

    # 3. Tool versions and results
    go_ver = run_cmd(["go", "version"], cwd=ROOT).stdout.strip()
    py_ver = run_cmd([sys.executable, "--version"], cwd=ROOT).stdout.strip()
    git_ver = run_cmd(["git", "--version"], cwd=ROOT).stdout.strip()

    tool_versions_content = f"{go_ver}\n{py_ver}\n{git_ver}\n"
    (EVIDENCE_DIR / "tool-versions.txt").write_text(tool_versions_content, encoding="utf-8")
    (EVIDENCE_DIR / "tool_versions.txt").write_text(tool_versions_content, encoding="utf-8")

    expected_results = {
        "task": "R63-T041",
        "exercise": str(EXERCISE_REL),
        "counts_before": {"total": 14, "included": 14, "excluded": 0},
        "counts_after": {"total": 14, "included": 14, "excluded": 0},
        "target_uuids": {
            uuid: f"TestClassifiesCorrectly/{suffix}" for uuid, suffix in TARGET_UUIDS.items()
        },
        "expected_stub_exit_nonzero": True,
        "expected_reference_exit_code": 0,
        "expected_executed_cases": 14,
    }

    actual_results = {
        "task": "R63-T041",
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

    results_report = {
        "task": "R63-T041",
        "exercise": str(EXERCISE_REL),
        "tool_versions": {
            "python": py_ver,
            "go": go_ver,
            "git": git_ver,
        },
        "inputs": {
            "config_path": str(config_path.relative_to(ROOT)),
            "tests_toml_path": str(tests_toml_path.relative_to(ROOT)),
            "target_uuids": list(TARGET_UUIDS.keys()),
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
        f"R63-T041 PASS: {len(passed)}/{len(subtests_run)} canonical cases passed against reference; "
        f"stub rc={stub_res.returncode}; counts=({len(included)} included, {len(excluded)} excluded)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
