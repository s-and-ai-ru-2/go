#!/usr/bin/env python3
"""Verification harness for R63-T026 (split-second-stopwatch)."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "split-second-stopwatch"
WORK_DIR = Path(__file__).resolve().parent
ALT_PATH = WORK_DIR / "alternative_split_second_stopwatch.go"
RESULTS_PATH = WORK_DIR / "results.json"
VERSIONS_PATH = WORK_DIR / "tool_versions.txt"
INPUTS_PATH = WORK_DIR / "inputs.json"

SUBTEST_PASS_RE = re.compile(r"^\s*--- PASS: (TestTime/\S+)", re.MULTILINE)
SUBTEST_FAIL_RE = re.compile(r"^\s*--- FAIL: (TestTime/\S+)", re.MULTILINE)


def run_cmd(cmd, cwd):
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )


def collect_tool_versions():
    go_res = run_cmd(["go", "version"], REPO_ROOT)
    py_res = run_cmd([sys.executable, "--version"], REPO_ROOT)
    if go_res.returncode != 0:
        raise RuntimeError(f"go version failed: {go_res.stderr.strip()}")
    if py_res.returncode != 0:
        raise RuntimeError(f"python3 --version failed: {py_res.stderr.strip()}")
    versions = {
        "go": go_res.stdout.strip(),
        "python3": py_res.stdout.strip(),
    }
    VERSIONS_PATH.write_text(
        f"{versions['go']}\n{versions['python3']}\n",
        encoding="utf-8",
    )
    return versions


def copy_exercise_to_temp(temp_root: Path) -> Path:
    dest = temp_root / "exercise"
    # Copy entire exercise directory including dotfiles without filtering
    shutil.copytree(EXERCISE_DIR, dest, symlinks=True)
    return dest


def count_enabled_tests(toml_path: Path) -> int:
    """Count enabled test cases in .meta/tests.toml (blocks without include = false)."""
    text = toml_path.read_text(encoding="utf-8")
    blocks = re.split(r"(?m)^\[([0-9a-f-]+)\]\s*$", text)
    # blocks[0] is header; pairs (uuid, body) follow
    enabled = 0
    for i in range(1, len(blocks), 2):
        body = blocks[i + 1]
        if not re.search(r"(?m)^\s*include\s*=\s*false\b", body):
            enabled += 1
    return enabled


def run_go_test_in_copy(candidate_name: str, candidate_file: Path, solution_rel: str) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"r63_t026_{candidate_name}_") as tmp:
        copy_dir = copy_exercise_to_temp(Path(tmp))
        if candidate_file is not None:
            target = copy_dir / solution_rel
            shutil.copyfile(candidate_file, target)

        proc = run_cmd(["go", "test", "-v", "-count=1", "./..."], copy_dir)
        passed_subtests = SUBTEST_PASS_RE.findall(proc.stdout)
        failed_subtests = SUBTEST_FAIL_RE.findall(proc.stdout)
        return {
            "candidate": candidate_name,
            "source": str(candidate_file.relative_to(REPO_ROOT)) if candidate_file else "learner_stub",
            "returncode": proc.returncode,
            "passed_count": len(passed_subtests),
            "failed_count": len(failed_subtests),
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }


def main() -> int:
    config_path = EXERCISE_DIR / ".meta" / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))

    solution_files = config["files"]["solution"]
    test_files = config["files"]["test"]
    example_files = config["files"]["example"]

    if len(solution_files) != 1 or len(example_files) != 1:
        raise AssertionError(f"Unexpected config.json file counts: {config['files']}")

    solution_rel = solution_files[0]
    example_rel = example_files[0]
    example_path = EXERCISE_DIR / example_rel

    expected_cases = count_enabled_tests(EXERCISE_DIR / ".meta" / "tests.toml")
    versions = collect_tool_versions()

    inputs_summary = {
        "exercise_dir": str(EXERCISE_DIR.relative_to(REPO_ROOT)),
        "solution_file": solution_rel,
        "test_files": test_files,
        "example_file": example_rel,
        "alternative_file": str(ALT_PATH.relative_to(REPO_ROOT)),
        "expected_enabled_cases": expected_cases,
    }
    INPUTS_PATH.write_text(json.dumps(inputs_summary, indent=2) + "\n", encoding="utf-8")

    stub_res = run_go_test_in_copy("learner_stub", None, solution_rel)
    ref_res = run_go_test_in_copy("reference_example", example_path, solution_rel)
    alt_res = run_go_test_in_copy("alternative", ALT_PATH, solution_rel)

    assertions = []

    # 1. Learner stub must still be unsolved (tests must fail)
    stub_unsolved = stub_res["returncode"] != 0
    assertions.append({
        "name": "learner_stub_unsolved",
        "expected": "non-zero exit (unsolved)",
        "actual": f"returncode={stub_res['returncode']}",
        "ok": stub_unsolved,
    })

    # 2. Reference and alternative must pass with non-zero test count == expected_cases
    for label, res in [("reference_example", ref_res), ("alternative", alt_res)]:
        rc_ok = res["returncode"] == 0
        count_ok = res["passed_count"] > 0 and res["passed_count"] == expected_cases
        no_fail_ok = res["failed_count"] == 0
        assertions.append({
            "name": f"{label}_exit_zero",
            "expected": 0,
            "actual": res["returncode"],
            "ok": rc_ok,
        })
        assertions.append({
            "name": f"{label}_executed_count",
            "expected": expected_cases,
            "actual": res["passed_count"],
            "ok": count_ok,
        })
        assertions.append({
            "name": f"{label}_no_failed_subtests",
            "expected": 0,
            "actual": res["failed_count"],
            "ok": no_fail_ok,
        })

    # 3. Both implementations must agree on the exact same executed count
    counts_match = ref_res["passed_count"] == alt_res["passed_count"]
    assertions.append({
        "name": "reference_and_alternative_agree",
        "expected": ref_res["passed_count"],
        "actual": alt_res["passed_count"],
        "ok": counts_match,
    })

    all_ok = all(a["ok"] for a in assertions)

    report = {
        "tool_versions": versions,
        "inputs": inputs_summary,
        "runs": {
            "learner_stub": {k: v for k, v in stub_res.items() if k != "stdout"},
            "reference_example": {k: v for k, v in ref_res.items() if k != "stdout"},
            "alternative": {k: v for k, v in alt_res.items() if k != "stdout"},
        },
        "assertions": assertions,
        "all_passed": all_ok,
    }
    RESULTS_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"Tool versions: {versions['go']} | {versions['python3']}")
    print(f"Expected enabled test cases: {expected_cases}")
    print(f"Learner stub: rc={stub_res['returncode']} (unsolved={stub_unsolved})")
    print(f"Reference:    rc={ref_res['returncode']}, passed={ref_res['passed_count']}, failed={ref_res['failed_count']}")
    print(f"Alternative:  rc={alt_res['returncode']}, passed={alt_res['passed_count']}, failed={alt_res['failed_count']}")

    if not all_ok:
        print("\nFAILED ASSERTIONS:", file=sys.stderr)
        for a in assertions:
            if not a["ok"]:
                print(f"  - {a['name']}: expected={a['expected']}, actual={a['actual']}", file=sys.stderr)
        return 1

    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
