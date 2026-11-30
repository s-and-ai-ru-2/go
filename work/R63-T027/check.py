#!/usr/bin/env python3
"""Verification harness for R63-T027 (rectangles)."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "rectangles"
HINTS_PATH = EXERCISE_DIR / ".docs" / "hints.md"
WORK_DIR = Path(__file__).resolve().parent
RESULTS_JSON_PATH = WORK_DIR / "results.json"
RESULTS_MD_PATH = WORK_DIR / "results.md"
VERSIONS_PATH = WORK_DIR / "tool_versions.txt"

SUBTEST_PASS_RE = re.compile(r"^\s*--- PASS: (TestRectangles/\S+)", re.MULTILINE)
SUBTEST_FAIL_RE = re.compile(r"^\s*--- FAIL: (TestRectangles/\S+)", re.MULTILINE)

MICRO_EXAMPLES = [
    {
        "name": "ascii_byte_indexing",
        "code": """package main

import "fmt"

func main() {
\trow := "+-+"
\tfmt.Printf("bytes=%d col1=%q isPlus=%t\\n", len(row), row[1], row[2] == '+')
}
""",
        "expected": "bytes=3 col1='-' isPlus=true",
    },
    {
        "name": "utf8_multibyte_pitfall",
        "code": """package main

import (
\t"fmt"
\t"unicode/utf8"
)

func main() {
\trow := "+─+"
\tfmt.Printf("bytes=%d runes=%d col1_byte=0x%x\\n", len(row), utf8.RuneCountInString(row), row[1])
}
""",
        "expected": "bytes=5 runes=3 col1_byte=0xe2",
    },
]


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


def run_exercise_in_temp(candidate_name: str, candidate_file: Path | None, solution_rel: str) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"r63_t027_{candidate_name}_") as tmp:
        copy_dir = Path(tmp) / "exercise"
        shutil.copytree(EXERCISE_DIR, copy_dir, symlinks=True)
        if candidate_file is not None:
            shutil.copyfile(candidate_file, copy_dir / solution_rel)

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


def run_micro_example(example: dict) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"r63_t027_{example['name']}_") as tmp:
        tmp_dir = Path(tmp)
        (tmp_dir / "go.mod").write_text("module microexample\n\ngo 1.27\n", encoding="utf-8")
        (tmp_dir / "main.go").write_text(example["code"], encoding="utf-8")
        proc = run_cmd(["go", "run", "."], tmp_dir)
        return {
            "name": example["name"],
            "returncode": proc.returncode,
            "expected": example["expected"],
            "actual": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
        }


def main() -> int:
    config = json.loads((EXERCISE_DIR / ".meta" / "config.json").read_text(encoding="utf-8"))
    solution_rel = config["files"]["solution"][0]
    example_rel = config["files"]["example"][0]
    test_files = config["files"]["test"]
    expected_cases = count_enabled_tests(EXERCISE_DIR / ".meta" / "tests.toml")
    versions = collect_tool_versions()

    stub_res = run_exercise_in_temp("learner_stub", None, solution_rel)
    ref_res = run_exercise_in_temp("reference_example", EXERCISE_DIR / example_rel, solution_rel)

    micro_results = [run_micro_example(ex) for ex in MICRO_EXAMPLES]
    hints_text = HINTS_PATH.read_text(encoding="utf-8")

    assertions = [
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
    ]

    for ex, res in zip(MICRO_EXAMPLES, micro_results):
        assertions.append({
            "name": f"micro_{ex['name']}_exit_zero",
            "expected": 0,
            "actual": res["returncode"],
            "ok": res["returncode"] == 0,
        })
        assertions.append({
            "name": f"micro_{ex['name']}_output_matches",
            "expected": res["expected"],
            "actual": res["actual"],
            "ok": res["actual"] == res["expected"],
        })
        assertions.append({
            "name": f"micro_{ex['name']}_documented_in_hints",
            "expected": "code and expected output present in hints.md",
            "actual": (ex["code"].strip() in hints_text) and (res["expected"] in hints_text),
            "ok": (ex["code"].strip() in hints_text) and (res["expected"] in hints_text),
        })

    all_ok = all(a["ok"] for a in assertions)

    report = {
        "tool_versions": versions,
        "inputs": {
            "exercise_dir": str(EXERCISE_DIR.relative_to(REPO_ROOT)),
            "solution_file": solution_rel,
            "test_files": test_files,
            "example_file": example_rel,
            "hints_file": str(HINTS_PATH.relative_to(REPO_ROOT)),
            "expected_enabled_cases": expected_cases,
        },
        "runs": {
            "learner_stub": {k: v for k, v in stub_res.items() if k != "stdout"},
            "reference_example": {k: v for k, v in ref_res.items() if k != "stdout"},
            "micro_examples": micro_results,
        },
        "assertions": assertions,
        "all_passed": all_ok,
    }
    RESULTS_JSON_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        "# Verification Results — R63-T027 (`rectangles`)",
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
        "## Micro-Examples",
    ]
    for res in micro_results:
        md_lines.append(
            f"- `{res['name']}`: `rc={res['returncode']}`, expected=`{res['expected']}`, actual=`{res['actual']}`"
        )
    md_lines.extend(["", f"**All assertions passed:** `{all_ok}`", ""])
    RESULTS_MD_PATH.write_text("\n".join(md_lines), encoding="utf-8")

    print(f"Tool versions: {versions['go']} | {versions['python3']}")
    print(f"Expected enabled test cases: {expected_cases}")
    print(f"Learner stub: rc={stub_res['returncode']} (unsolved={stub_res['returncode'] != 0})")
    print(f"Reference:    rc={ref_res['returncode']}, passed={ref_res['passed_count']}, failed={ref_res['failed_count']}")
    for res in micro_results:
        print(f"Micro-example {res['name']}: rc={res['returncode']}, output={res['actual']!r} (expected={res['expected']!r})")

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
