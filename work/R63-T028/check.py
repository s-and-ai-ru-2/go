#!/usr/bin/env python3
"""Verification harness for R63-T028 (go-counting)."""

import copy
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "go-counting"
CHECKER_PATH = REPO_ROOT / "tools" / "course_checks" / "r63-t028.py"
MAINT_DOC_PATH = REPO_ROOT / "docs" / "maintenance" / "go-counting.md"
WORK_DIR = Path(__file__).resolve().parent
RESULTS_JSON_PATH = WORK_DIR / "results.json"
RESULTS_MD_PATH = WORK_DIR / "results.md"
VERSIONS_PATH = WORK_DIR / "tool_versions.txt"

SUBTEST_PASS_RE = re.compile(r"^\s*--- PASS: (TestTerritor(?:y|ies)/\S+)", re.MULTILINE)
SUBTEST_FAIL_RE = re.compile(r"^\s*--- FAIL: (TestTerritor(?:y|ies)/\S+)", re.MULTILINE)

spec = importlib.util.spec_from_file_location("r63_t028_checker", CHECKER_PATH)
checker_mod = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(checker_mod)
validate_config_files = checker_mod.validate_config_files
ConfigValidationError = checker_mod.ConfigValidationError


def run_cmd(cmd, cwd):
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, check=False)


def collect_tool_versions():
    go_res = run_cmd(["go", "version"], REPO_ROOT)
    py_res = run_cmd([sys.executable, "--version"], REPO_ROOT)
    if go_res.returncode != 0:
        raise RuntimeError(f"go version failed: {go_res.stderr.strip()}")
    if py_res.returncode != 0:
        raise RuntimeError(f"python3 --version failed: {py_res.stderr.strip()}")
    versions = {"go": go_res.stdout.strip(), "python3": py_res.stdout.strip()}
    VERSIONS_PATH.write_text(f"{versions['go']}\n{versions['python3']}\n", encoding="utf-8")
    return versions


def count_enabled_tests(toml_path: Path) -> int:
    text = toml_path.read_text(encoding="utf-8")
    blocks = re.split(r"(?m)^\[([0-9a-f-]+)\]\s*$", text)
    enabled = 0
    for i in range(1, len(blocks), 2):
        body = blocks[i + 1]
        if not re.search(r"(?m)^\s*include\s*=\s*false\b", body):
            enabled += 1
    return enabled


def run_go_test_in_temp(candidate_name: str, substitute_example: bool, solution_rel: str, example_rel: str) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"r63_t028_{candidate_name}_") as tmp:
        copy_dir = Path(tmp) / "exercise"
        shutil.copytree(EXERCISE_DIR, copy_dir, symlinks=True)
        if substitute_example:
            shutil.copyfile(copy_dir / example_rel, copy_dir / solution_rel)

        proc = run_cmd(["go", "test", "-v", "-count=1", "./..."], copy_dir)
        passed = SUBTEST_PASS_RE.findall(proc.stdout)
        failed = SUBTEST_FAIL_RE.findall(proc.stdout)
        return {
            "candidate": candidate_name,
            "returncode": proc.returncode,
            "passed_count": len(passed),
            "failed_count": len(failed),
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }


def run_invalid_fixture_checks(real_config: dict) -> list[dict]:
    fixtures = [
        ("missing_example", "example", [".meta/does_not_exist.go"], "missing_example"),
        ("missing_test", "test", ["go_counting_test.go", "missing_cases_test.go"], "missing_test"),
        ("outside_exercise_path", "solution", ["../outside_escape.go"], "outside_exercise"),
    ]
    results = []
    with tempfile.TemporaryDirectory(prefix="r63_t028_fixtures_") as tmp:
        copy_dir = Path(tmp) / "exercise"
        shutil.copytree(EXERCISE_DIR, copy_dir, symlinks=True)
        for name, role, value, expected_reason in fixtures:
            bad_cfg = copy.deepcopy(real_config)
            bad_cfg["files"][role] = value
            actual_reason = None
            actual_msg = ""
            try:
                validate_config_files(copy_dir, bad_cfg)
            except ConfigValidationError as err:
                actual_reason = err.reason
                actual_msg = err.message
            results.append({
                "fixture": name,
                "expected_reason": expected_reason,
                "actual_reason": actual_reason,
                "message": actual_msg,
                "ok": actual_reason == expected_reason,
            })
    return results


def main() -> int:
    config_path = EXERCISE_DIR / ".meta" / "config.json"
    real_config = json.loads(config_path.read_text(encoding="utf-8"))
    versions = collect_tool_versions()
    expected_cases = count_enabled_tests(EXERCISE_DIR / ".meta" / "tests.toml")

    # 1. Validate real config.json
    real_resolved = validate_config_files(EXERCISE_DIR, real_config)
    solution_rel = real_config["files"]["solution"][0]
    example_rel = real_config["files"]["example"][0]
    test_rels = real_config["files"]["test"]

    # 2. Validate 3 deliberately invalid fixtures
    fixture_results = run_invalid_fixture_checks(real_config)

    # 3. Verify learner stub is unsolved and reference passes in temp copies
    stub_res = run_go_test_in_temp("learner_stub", False, solution_rel, example_rel)
    ref_res = run_go_test_in_temp("reference_example", True, solution_rel, example_rel)

    # 4. Verify maintenance doc mentions all real paths
    maint_text = MAINT_DOC_PATH.read_text(encoding="utf-8")
    maint_has_paths = all(p in maint_text for p in [solution_rel, example_rel, *test_rels])

    assertions = [
        {
            "name": "real_config_valid",
            "expected": "all declared files resolved inside exercise",
            "actual": {k: [str(p.relative_to(EXERCISE_DIR.resolve())) for p in v] for k, v in real_resolved.items()},
            "ok": True,
        },
        {
            "name": "learner_stub_unsolved",
            "expected": "non-zero exit",
            "actual": f"returncode={stub_res['returncode']}",
            "ok": stub_res["returncode"] != 0,
        },
        {
            "name": "reference_exit_zero",
            "expected": 0,
            "actual": ref_res["returncode"],
            "ok": ref_res["returncode"] == 0,
        },
        {
            "name": "reference_executed_count",
            "expected": expected_cases,
            "actual": ref_res["passed_count"],
            "ok": ref_res["passed_count"] > 0 and ref_res["passed_count"] == expected_cases,
        },
        {
            "name": "reference_no_failed_subtests",
            "expected": 0,
            "actual": ref_res["failed_count"],
            "ok": ref_res["failed_count"] == 0,
        },
        {
            "name": "maintenance_doc_names_paths",
            "expected": True,
            "actual": maint_has_paths,
            "ok": maint_has_paths,
        },
    ]

    for fr in fixture_results:
        assertions.append({
            "name": f"fixture_{fr['fixture']}",
            "expected": fr["expected_reason"],
            "actual": fr["actual_reason"],
            "ok": fr["ok"],
        })

    all_ok = all(a["ok"] for a in assertions)

    report = {
        "tool_versions": versions,
        "inputs": {
            "exercise_dir": str(EXERCISE_DIR.relative_to(REPO_ROOT)),
            "solution_file": solution_rel,
            "test_files": test_rels,
            "example_file": example_rel,
            "expected_enabled_cases": expected_cases,
        },
        "runs": {
            "learner_stub": {k: v for k, v in stub_res.items() if k != "stdout"},
            "reference_example": {k: v for k, v in ref_res.items() if k != "stdout"},
            "invalid_fixtures": fixture_results,
        },
        "assertions": assertions,
        "all_passed": all_ok,
    }
    RESULTS_JSON_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        "# Verification Results — R63-T028 (`go-counting`)",
        "",
        "## Tool Versions",
        f"- `{versions['go']}`",
        f"- `{versions['python3']}`",
        "",
        "## Exercise Test Runs",
        f"- Expected enabled cases (`.meta/tests.toml`): `{expected_cases}`",
        f"- Learner stub (`{solution_rel}`): `rc={stub_res['returncode']}` (unsolved={stub_res['returncode'] != 0})",
        f"- Reference (`.meta/example.go`): `rc={ref_res['returncode']}`, `passed={ref_res['passed_count']}`, `failed={ref_res['failed_count']}`",
        "",
        "## Invalid Metadata Fixture Checks",
    ]
    for fr in fixture_results:
        md_lines.append(
            f"- `{fr['fixture']}`: expected=`{fr['expected_reason']}`, actual=`{fr['actual_reason']}` (`ok={fr['ok']}`)"
        )
    md_lines.extend(["", f"**All assertions passed:** `{all_ok}`", ""])
    RESULTS_MD_PATH.write_text("\n".join(md_lines), encoding="utf-8")

    print(f"Tool versions: {versions['go']} | {versions['python3']}")
    print(f"Expected enabled test cases: {expected_cases}")
    print(f"Learner stub: rc={stub_res['returncode']} (unsolved={stub_res['returncode'] != 0})")
    print(f"Reference:    rc={ref_res['returncode']}, passed={ref_res['passed_count']}, failed={ref_res['failed_count']}")
    for fr in fixture_results:
        print(f"Fixture {fr['fixture']}: expected={fr['expected_reason']}, actual={fr['actual_reason']} (ok={fr['ok']})")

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
