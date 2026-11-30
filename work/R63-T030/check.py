#!/usr/bin/env python3
"""Verification harness for R63-T030 (line-up)."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "line-up"
HINTS_PATH = EXERCISE_DIR / ".docs" / "hints.md"
WORK_DIR = Path(__file__).resolve().parent
RESULTS_JSON_PATH = WORK_DIR / "results.json"
RESULTS_MD_PATH = WORK_DIR / "results.md"
VERSIONS_PATH = WORK_DIR / "tool_versions.txt"

SUBTEST_PASS_RE = re.compile(r"^\s*--- PASS: (TestFormat/\S+)", re.MULTILINE)
SUBTEST_FAIL_RE = re.compile(r"^\s*--- FAIL: (TestFormat/\S+)", re.MULTILINE)

# Decision table from hints.md: (number, expected_suffix)
# Source: cases_test.go — exact test inputs
DECISION_TABLE = [
    (1,   "st"),
    (2,   "nd"),
    (3,   "rd"),
    (4,   "th"),
    (5,   "th"),
    (6,   "th"),
    (7,   "th"),
    (8,   "th"),
    (9,   "th"),
    (10,  "th"),
    (11,  "th"),
    (12,  "th"),
    (13,  "th"),
    (21,  "st"),
    (22,  "nd"),
    (33,  "rd"),
    (52,  "nd"),
    (62,  "nd"),
    (72,  "nd"),
    (91,  "st"),
    (100, "th"),
    (101, "st"),
    (112, "th"),
    (123, "rd"),
    (972, "nd"),
]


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


def compute_suffix(number: int) -> str:
    """Reference suffix logic matching example.go."""
    suffix = "th"
    if number % 100 // 10 != 1:
        last = number % 10
        if last == 1:
            suffix = "st"
        elif last == 2:
            suffix = "nd"
        elif last == 3:
            suffix = "rd"
    return suffix


def verify_decision_table(cases_test_path: Path) -> list[dict]:
    """Assert each decision table row matches cases_test.go and the reference suffix logic."""
    text = cases_test_path.read_text(encoding="utf-8")
    results = []
    for number, expected_suffix in DECISION_TABLE:
        # Find the expected output for this number in cases_test.go
        pattern = re.compile(
            rf"number:\s+{number},\s*\n\s+expected:\s+\"([^\"]+)\"",
            re.MULTILINE,
        )
        m = pattern.search(text)
        if m is None:
            results.append({
                "number": number,
                "expected_suffix": expected_suffix,
                "found_in_cases": False,
                "table_matches_reference": False,
                "ok": False,
                "note": "not found in cases_test.go",
            })
            continue
        expected_sentence = m.group(1)
        # Extract the suffix from the sentence (characters between number and " customer")
        suffix_m = re.search(rf"{number}([a-z]+) customer", expected_sentence)
        actual_suffix_in_cases = suffix_m.group(1) if suffix_m else None
        ref_suffix = compute_suffix(number)
        ok = (expected_suffix == actual_suffix_in_cases == ref_suffix)
        results.append({
            "number": number,
            "expected_suffix": expected_suffix,
            "cases_suffix": actual_suffix_in_cases,
            "reference_suffix": ref_suffix,
            "ok": ok,
        })
    return results


def run_go_test_in_temp(candidate_name: str, substitute: bool, solution_rel: str, example_rel: str) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"r63_t030_{candidate_name}_") as tmp:
        copy_dir = Path(tmp) / "exercise"
        shutil.copytree(EXERCISE_DIR, copy_dir, symlinks=True)
        if substitute:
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


def main() -> int:
    config = json.loads((EXERCISE_DIR / ".meta" / "config.json").read_text(encoding="utf-8"))
    solution_rel = config["files"]["solution"][0]
    example_rel = config["files"]["example"][0]
    test_files = config["files"]["test"]
    expected_cases = count_enabled_tests(EXERCISE_DIR / ".meta" / "tests.toml")
    versions = collect_tool_versions()

    stub_res = run_go_test_in_temp("learner_stub", False, solution_rel, example_rel)
    ref_res = run_go_test_in_temp("reference_example", True, solution_rel, example_rel)

    table_results = verify_decision_table(EXERCISE_DIR / "cases_test.go")
    table_all_ok = all(r["ok"] for r in table_results)

    hints_text = HINTS_PATH.read_text(encoding="utf-8")
    # Check a sample of key suffixes are documented in hints.md
    sample_checks = [
        ("11", "th", "11 | 11 | 1 | 1 | `th`"),
        ("22", "nd", "22 | 22 | 2 | 2 | `nd`"),
        ("112", "th", "112 | 12 | 1 | 2 | `th`"),
    ]
    hints_check = all(snippet in hints_text for _, _, snippet in sample_checks)

    assertions = [
        {"name": "learner_stub_unsolved", "expected": True, "actual": stub_res["returncode"] != 0, "ok": stub_res["returncode"] != 0},
        {"name": "reference_exit_zero", "expected": 0, "actual": ref_res["returncode"], "ok": ref_res["returncode"] == 0},
        {"name": "reference_executed_count", "expected": expected_cases, "actual": ref_res["passed_count"], "ok": ref_res["passed_count"] == expected_cases and ref_res["passed_count"] > 0},
        {"name": "reference_no_failed_subtests", "expected": 0, "actual": ref_res["failed_count"], "ok": ref_res["failed_count"] == 0},
        {"name": "decision_table_all_rows_match", "expected": True, "actual": table_all_ok, "ok": table_all_ok},
        {"name": "hints_md_documents_key_cases", "expected": True, "actual": hints_check, "ok": hints_check},
    ]

    all_ok = all(a["ok"] for a in assertions)

    report = {
        "tool_versions": versions,
        "inputs": {
            "exercise_dir": str(EXERCISE_DIR.relative_to(REPO_ROOT)),
            "solution_file": solution_rel,
            "test_files": test_files,
            "example_file": example_rel,
            "expected_enabled_cases": expected_cases,
        },
        "runs": {
            "learner_stub": {k: v for k, v in stub_res.items() if k != "stdout"},
            "reference_example": {k: v for k, v in ref_res.items() if k != "stdout"},
        },
        "decision_table": table_results,
        "assertions": assertions,
        "all_passed": all_ok,
    }
    RESULTS_JSON_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        "# Verification Results — R63-T030 (`line-up`)",
        "",
        "## Tool Versions",
        f"- `{versions['go']}`",
        f"- `{versions['python3']}`",
        "",
        "## Exercise Test Runs",
        f"- Expected enabled cases: `{expected_cases}`",
        f"- Learner stub: `rc={stub_res['returncode']}` (unsolved=`{stub_res['returncode'] != 0}`)",
        f"- Reference: `rc={ref_res['returncode']}`, `passed={ref_res['passed_count']}`, `failed={ref_res['failed_count']}`",
        "",
        "## Decision Table Verification",
    ]
    for r in table_results:
        status = "✓" if r["ok"] else "✗"
        md_lines.append(f"- {status} `number={r['number']}`: table=`{r['expected_suffix']}`, cases=`{r.get('cases_suffix')}`, reference=`{r.get('reference_suffix')}`")
    md_lines.extend(["", f"**All assertions passed:** `{all_ok}`", ""])
    RESULTS_MD_PATH.write_text("\n".join(md_lines), encoding="utf-8")

    print(f"Tool versions: {versions['go']} | {versions['python3']}")
    print(f"Expected enabled test cases: {expected_cases}")
    print(f"Learner stub: rc={stub_res['returncode']} (unsolved={stub_res['returncode'] != 0})")
    print(f"Reference:    rc={ref_res['returncode']}, passed={ref_res['passed_count']}, failed={ref_res['failed_count']}")
    print(f"Decision table: all_ok={table_all_ok} ({len([r for r in table_results if r['ok']])}/{len(table_results)} rows matched)")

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
