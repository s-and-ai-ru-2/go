#!/usr/bin/env python3
"""Verification harness for R63-T029 (roman-numerals)."""

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "roman-numerals"
RUNNER_PATH = REPO_ROOT / "tools" / "course_checks" / "r63-t029.py"
WORK_DIR = Path(__file__).resolve().parent
RESULTS_JSON_PATH = WORK_DIR / "results.json"
RESULTS_MD_PATH = WORK_DIR / "results.md"
VERSIONS_PATH = WORK_DIR / "tool_versions.txt"

spec = importlib.util.spec_from_file_location("r63_t029_runner", RUNNER_PATH)
runner = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(runner)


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


def check_learner_stub_unsolved(solution_rel: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="r63_t029_stub_") as tmp:
        copy_dir = Path(tmp) / "exercise"
        shutil.copytree(EXERCISE_DIR, copy_dir, symlinks=True)
        proc = run_cmd(["go", "test", "-count=1", "./..."], copy_dir)
        return {"returncode": proc.returncode, "unsolved": proc.returncode != 0}


def main() -> int:
    config = json.loads((EXERCISE_DIR / ".meta" / "config.json").read_text(encoding="utf-8"))
    versions = collect_tool_versions()
    enabled_toml_cases = count_enabled_tests(EXERCISE_DIR / ".meta" / "tests.toml")
    # roman_numerals_test.go also defines 3 invalid-input cases in TestRomanNumeralsInvalid
    expected_total_subtests = enabled_toml_cases + 3

    stub_res = check_learner_stub_unsolved(config["files"]["solution"][0])

    # Scenario (a): real reference
    real_res = runner.run_isolated()

    # Scenario (b): deliberately failing reference in a temp file
    with tempfile.TemporaryDirectory(prefix="r63_t029_badref_") as bad_tmp:
        bad_ref = Path(bad_tmp) / "bad_example.go"
        bad_ref.write_text(
            'package romannumerals\n\nfunc ToRomanNumeral(input int) (string, error) {\n\treturn "WRONG", nil\n}\n',
            encoding="utf-8",
        )
        failing_res = runner.run_isolated(candidate_override=bad_ref)

    # Scenario (c): empty test selection (zero-test run)
    zero_test_res = runner.run_isolated(run_filter="^NoSuchTestMatches$")

    # Scenario (d): simulated mid-run interruption
    interrupt_res = runner.run_isolated(simulate_interrupt=True)

    assertions = [
        {"name": "learner_stub_unsolved", "expected": True, "actual": stub_res["unsolved"], "ok": stub_res["unsolved"]},
        {"name": "real_ref_ok", "expected": True, "actual": real_res["ok"], "ok": real_res["ok"]},
        {
            "name": "real_ref_executed_count",
            "expected": expected_total_subtests,
            "actual": real_res["executed_count"],
            "ok": real_res["executed_count"] == expected_total_subtests,
        },
        {
            "name": "failing_ref_rejected",
            "expected": "nonzero_exit",
            "actual": failing_res["failure_reason"],
            "ok": (not failing_res["ok"]) and failing_res["failure_reason"] == "nonzero_exit",
        },
        {
            "name": "zero_tests_rejected",
            "expected": "zero_tests",
            "actual": zero_test_res["failure_reason"],
            "ok": (not zero_test_res["ok"]) and zero_test_res["failure_reason"] == "zero_tests" and zero_test_res["executed_count"] == 0,
        },
        {
            "name": "interrupt_handled_and_cleaned",
            "expected": "interrupted",
            "actual": interrupt_res["failure_reason"],
            "ok": interrupt_res["interrupted"] and interrupt_res["temp_cleaned"] and interrupt_res["hashes_identical"],
        },
    ]

    for label, res in [
        ("real_ref", real_res),
        ("failing_ref", failing_res),
        ("zero_tests", zero_test_res),
        ("interrupt", interrupt_res),
    ]:
        assertions.append({
            "name": f"{label}_temp_cleaned",
            "expected": True,
            "actual": res["temp_cleaned"],
            "ok": res["temp_cleaned"],
        })
        assertions.append({
            "name": f"{label}_hashes_identical",
            "expected": True,
            "actual": res["hashes_identical"],
            "ok": res["hashes_identical"],
        })

    all_ok = all(a["ok"] for a in assertions)

    def compact_run(r: dict) -> dict:
        return {k: v for k, v in r.items() if k != "stdout"}

    report = {
        "tool_versions": versions,
        "inputs": {
            "exercise_dir": str(EXERCISE_DIR.relative_to(REPO_ROOT)),
            "solution_file": config["files"]["solution"][0],
            "test_files": config["files"]["test"],
            "example_file": config["files"]["example"][0],
            "enabled_toml_cases": enabled_toml_cases,
            "expected_total_subtests": expected_total_subtests,
        },
        "runs": {
            "learner_stub": stub_res,
            "real_reference": compact_run(real_res),
            "failing_reference": compact_run(failing_res),
            "zero_test_selection": compact_run(zero_test_res),
            "simulated_interrupt": compact_run(interrupt_res),
        },
        "assertions": assertions,
        "all_passed": all_ok,
    }
    RESULTS_JSON_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        "# Verification Results — R63-T029 (`roman-numerals`)",
        "",
        "## Tool Versions",
        f"- `{versions['go']}`",
        f"- `{versions['python3']}`",
        "",
        "## Scenarios",
        f"- Learner stub (`roman_numerals.go`): `rc={stub_res['returncode']}` (unsolved=`{stub_res['unsolved']}`)",
        f"- (a) Real reference: `ok={real_res['ok']}`, `executed={real_res['executed_count']}` (expected `{expected_total_subtests}`), `temp_cleaned={real_res['temp_cleaned']}`, `hashes_identical={real_res['hashes_identical']}`",
        f"- (b) Failing reference: `ok={failing_res['ok']}`, `reason={failing_res['failure_reason']}`, `failed={failing_res['failed_count']}`, `temp_cleaned={failing_res['temp_cleaned']}`, `hashes_identical={failing_res['hashes_identical']}`",
        f"- (c) Empty test selection: `ok={zero_test_res['ok']}`, `reason={zero_test_res['failure_reason']}`, `executed={zero_test_res['executed_count']}`, `temp_cleaned={zero_test_res['temp_cleaned']}`, `hashes_identical={zero_test_res['hashes_identical']}`",
        f"- (d) Simulated interruption: `interrupted={interrupt_res['interrupted']}`, `temp_cleaned={interrupt_res['temp_cleaned']}`, `hashes_identical={interrupt_res['hashes_identical']}`",
        "",
        "## Learner File SHA-256 Hashes (Before & After)",
    ]
    for rel, digest in real_res["hashes_before"].items():
        md_lines.append(f"- `{rel}`: `{digest}`")
    md_lines.extend(["", f"**All assertions passed:** `{all_ok}`", ""])
    RESULTS_MD_PATH.write_text("\n".join(md_lines), encoding="utf-8")

    print(f"Tool versions: {versions['go']} | {versions['python3']}")
    print(f"Learner stub: rc={stub_res['returncode']} (unsolved={stub_res['unsolved']})")
    print(f"(a) Real reference:      ok={real_res['ok']}, executed={real_res['executed_count']}/{expected_total_subtests}, temp_cleaned={real_res['temp_cleaned']}, hashes_identical={real_res['hashes_identical']}")
    print(f"(b) Failing reference:   ok={failing_res['ok']}, reason={failing_res['failure_reason']}, failed={failing_res['failed_count']}, temp_cleaned={failing_res['temp_cleaned']}, hashes_identical={failing_res['hashes_identical']}")
    print(f"(c) Empty test run:      ok={zero_test_res['ok']}, reason={zero_test_res['failure_reason']}, executed={zero_test_res['executed_count']}, temp_cleaned={zero_test_res['temp_cleaned']}, hashes_identical={zero_test_res['hashes_identical']}")
    print(f"(d) Simulated interrupt: interrupted={interrupt_res['interrupted']}, temp_cleaned={interrupt_res['temp_cleaned']}, hashes_identical={interrupt_res['hashes_identical']}")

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
