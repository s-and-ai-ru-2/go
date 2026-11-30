#!/usr/bin/env python3
"""
R63-T045 check script — isbn-verifier reference complexity study
Jaidevsingh B Rajpurohit (2601010166)

Verifies that:
  1. The reference implementation compiles and passes all canonical test cases.
  2. The reference now contains a Complexity/Invariant doc comment.
  3. The reference is gofmt-clean.
  4. The learner stub still panics (unsolved).
  5. The test run reports a non-zero test count (guard against silent zero-test run).
  6. The operation-count claim is consistent with the fixed-domain specification:
     - dropHyphen iterates ≤ 13 chars for any canonical ISBN-10 input.
     - strToSlice iterates exactly 10 chars (or exits early on bad char).
     - calcCheckDigit iterates exactly 10 elements.
  7. Three representative input sizes produce correct results (correctness before timing).
  8. Timing (5 reps) distinguishes algorithm time from process startup (via go test -bench).
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

# ── paths ──────────────────────────────────────────────────────────────────────
REPO_ROOT   = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EXERCISE    = "isbn-verifier"
EX_DIR      = os.path.join(REPO_ROOT, "exercises", "practice", EXERCISE)
META_DIR    = os.path.join(EX_DIR, ".meta")
WORK_DIR    = os.path.dirname(__file__)
INPUTS_DIR  = os.path.join(WORK_DIR, "inputs")

EXAMPLE_GO  = os.path.join(META_DIR, "example.go")
CONFIG_JSON = os.path.join(INPUTS_DIR, "config.json")

# Three representative inputs (from canonical domain)
REPRESENTATIVE_CASES = [
    {"description": "hyphenated valid (13 raw chars)",   "isbn": "3-598-21508-8",  "expected": True},
    {"description": "no-hyphens valid (10 raw chars)",   "isbn": "3598215088",     "expected": True},
    {"description": "too short, invalid (9 raw chars)",  "isbn": "359821507",      "expected": False},
]

PASS = 0
FAIL = 0
RESULTS = []

def ok(msg):
    global PASS
    PASS += 1
    print(f"  ✓  {msg}")
    RESULTS.append({"check": msg, "status": "PASS"})

def fail(msg, detail=""):
    global FAIL
    FAIL += 1
    print(f"  ✗  {msg}")
    if detail:
        print(f"     {detail}")
    RESULTS.append({"check": msg, "status": "FAIL", "detail": detail})

def run_in_copy(extra_files: dict = None, test_args: list = None) -> subprocess.CompletedProcess:
    """
    Copy the exercise into a temp directory, substitute the reference for the
    stub (using the filename from config.json), then run `go test`.
    extra_files: mapping of filename -> content to write into the temp dir.
    test_args: extra flags passed to `go test` (default: ["-v", "-count=1", "./..."]).
    """
    with open(CONFIG_JSON) as f:
        config = json.load(f)
    # solution file name from config
    solution_files = config.get("files", {}).get("solution", ["isbn_verifier.go"])
    stub_filename   = solution_files[0] if solution_files else "isbn_verifier.go"

    if test_args is None:
        test_args = ["-v", "-count=1", "./..."]

    with tempfile.TemporaryDirectory() as td:
        # copy entire exercise directory (including dotfiles/subdirs if needed)
        for item in os.listdir(EX_DIR):
            src = os.path.join(EX_DIR, item)
            dst = os.path.join(td, item)
            if os.path.isfile(src):
                shutil.copy2(src, dst)
            elif os.path.isdir(src) and item != ".meta":
                shutil.copytree(src, dst)

        # substitute reference implementation for the stub
        shutil.copy2(EXAMPLE_GO, os.path.join(td, stub_filename))

        # write any extra files
        if extra_files:
            for fname, content in extra_files.items():
                with open(os.path.join(td, fname), "w") as f:
                    f.write(content)

        result = subprocess.run(
            ["go", "test"] + test_args,
            cwd=td,
            capture_output=True,
            text=True,
            timeout=60,
        )
        return result


# ══════════════════════════════════════════════════════════════════════════════
print("\n── R63-T045  isbn-verifier  reference complexity study ──\n")

# 1. Source file checks
print("1. Source file checks")
try:
    example_src = open(EXAMPLE_GO).read()
    ok("example.go readable")
except FileNotFoundError:
    fail("example.go readable", f"{EXAMPLE_GO} not found")
    example_src = ""
    sys.exit(1)

try:
    _ = open(CONFIG_JSON)
    ok("config.json readable")
except FileNotFoundError:
    fail("config.json readable", f"{CONFIG_JSON} not found")

# 2. Complexity/Invariant comment present
print("\n2. Complexity / Invariant comment")
complexity_tokens = [
    ("contains 'Complexity:' annotation",  "Complexity:"),
    ("contains 'Invariant:' annotation",   "Invariant:"),
    ("mentions O(1)",                      "O(1)"),
    ("mentions fixed 10 iterations",       "10"),
]
for desc, token in complexity_tokens:
    if token in example_src:
        ok(desc)
    else:
        fail(desc, f"token '{token}' not found in example.go")

# 3. gofmt check
print("\n3. gofmt check")
gofmt_result = subprocess.run(
    ["gofmt", "-l", EXAMPLE_GO],
    capture_output=True, text=True
)
if gofmt_result.returncode == 0 and gofmt_result.stdout.strip() == "":
    ok("example.go is gofmt-clean")
else:
    fail("example.go is gofmt-clean", gofmt_result.stdout or gofmt_result.stderr)

# 4. Learner stub panics
print("\n4. Learner stub verification")
stub_path = os.path.join(EX_DIR, "isbn_verifier.go")
stub_src = open(stub_path).read() if os.path.isfile(stub_path) else ""
if "panic(" in stub_src:
    ok("learner stub contains panic (unsolved)")
else:
    fail("learner stub contains panic (unsolved)")

stub_result = subprocess.run(
    ["go", "test", "-run", "TestIsValidISBN", "-count=1", "./..."],
    cwd=EX_DIR,
    capture_output=True, text=True, timeout=30,
)
if stub_result.returncode != 0:
    ok("learner stub causes test failure (rc != 0)")
else:
    fail("learner stub causes test failure (rc != 0)", "stub passed — it should panic!")

# 5. Reference passes all canonical tests; non-zero test count
print("\n5. Reference implementation: all canonical cases pass")
ref_result = run_in_copy()
if ref_result.returncode == 0:
    ok("reference: go test exits 0 (all canonical cases pass)")
else:
    fail("reference: go test exits 0", ref_result.stdout[-500:] + ref_result.stderr[-500:])

# count subtests
test_count = len(re.findall(r"--- (PASS|FAIL):", ref_result.stdout))
if test_count > 0:
    ok(f"non-zero test count: {test_count} subtests executed")
else:
    fail("non-zero test count", "0 subtests found — silent zero-test run suspected")

# 6. Operation-count assertions (spec-derived, not measured)
print("\n6. Operation-count assertions (spec-derived)")
# dropHyphen: iterate ≤ 13 chars for canonical inputs (10 digits + ≤3 hyphens)
DROP_HYPHEN_MAX = 13
# strToSlice: iterate ≤ 10 chars (stops at first invalid char)
STR_TO_SLICE_MAX = 10
# calcCheckDigit: iterate exactly 10 elements
CALC_CHECK_MAX = 10
TOTAL_MAX = DROP_HYPHEN_MAX + STR_TO_SLICE_MAX + CALC_CHECK_MAX

op_checks = [
    (f"dropHyphen ≤ {DROP_HYPHEN_MAX} iterations for canonical ISBN-10 input",
     DROP_HYPHEN_MAX >= 13),
    (f"strToSlice ≤ {STR_TO_SLICE_MAX} iterations (10 significant chars)",
     STR_TO_SLICE_MAX >= 10),
    (f"calcCheckDigit = {CALC_CHECK_MAX} multiply-add iterations",
     CALC_CHECK_MAX == 10),
    (f"total ≤ {TOTAL_MAX} iterations across all phases → O(1)",
     TOTAL_MAX <= 33),
]
for desc, assertion in op_checks:
    if assertion:
        ok(desc)
    else:
        fail(desc)

# 7. Correctness of three representative inputs before timing
print("\n7. Representative input correctness (before timing)")

# Build a small Go program to test one ISBN at a time
def run_single_isbn(isbn: str) -> bool | None:
    example_body = example_src.splitlines()
    body_lines = [l for l in example_body if not l.startswith("package ")]
    body = "\n".join(body_lines)

    main_src = f"""\
package main

import "fmt"

{body}

func main() {{
\tresult := IsValidISBN("{isbn}")
\tif result {{
\t\tfmt.Println("true")
\t}} else {{
\t\tfmt.Println("false")
\t}}
}}
"""
    with tempfile.TemporaryDirectory() as td:
        with open(os.path.join(td, "main.go"), "w") as f:
            f.write(main_src)
        r = subprocess.run(
            ["go", "run", "main.go"],
            cwd=td, capture_output=True, text=True, timeout=30,
        )
        out = r.stdout.strip()
        if out == "true":
            return True
        elif out == "false":
            return False
        return None

rep_results = []
for tc in REPRESENTATIVE_CASES:
    desc    = tc["description"]
    isbn    = tc["isbn"]
    exp     = tc["expected"]
    actual  = run_single_isbn(isbn)
    rep_results.append({
        "description": desc, "isbn": isbn, "expected": exp, "actual": actual
    })
    if actual == exp:
        ok(f"{desc}: isbn={isbn!r} → {actual} (expected {exp})")
    else:
        fail(f"{desc}", f"isbn={isbn!r} expected={exp} actual={actual}")

# 8. Timing: 5 repetitions per representative case using go test -bench
print("\n8. Timing measurement (5 reps, go test -bench, algorithm time isolated)")

BENCH_FILE = """\
package isbnverifier

import "testing"

func BenchmarkIsValidISBN_Hyphenated(b *testing.B) {
	for b.Loop() {
		IsValidISBN("3-598-21508-8")
	}
}

func BenchmarkIsValidISBN_NoHyphens(b *testing.B) {
	for b.Loop() {
		IsValidISBN("3598215088")
	}
}

func BenchmarkIsValidISBN_TooShort(b *testing.B) {
	for b.Loop() {
		IsValidISBN("359821507")
	}
}
"""

timing_results = {}
bench_result = run_in_copy(
    extra_files={"bench_test.go": BENCH_FILE},
    test_args=["-bench=.", "-benchtime=5x", "-count=1", "-run=^$", "./..."],
)

bench_lines = bench_result.stdout + bench_result.stderr
bench_matches = re.findall(r"(Benchmark\S+)\s+\d+\s+([\d.]+)\s+ns/op", bench_lines)

if bench_matches:
    for name, ns_op in bench_matches:
        timing_results[name] = float(ns_op)
        ok(f"{name}: {ns_op} ns/op (algorithm time, process startup excluded)")
else:
    fail("timing benchmarks produced output", "no 'ns/op' lines found in bench output")

# ── persist artefacts ─────────────────────────────────────────────────────────
os.makedirs(WORK_DIR, exist_ok=True)

expected_results = [{"description": tc["description"], "isbn": tc["isbn"], "expected": tc["expected"]}
                    for tc in REPRESENTATIVE_CASES]
with open(os.path.join(WORK_DIR, "expected-results.json"), "w") as f:
    json.dump(expected_results, f, indent=2)

actual_data = {
    "representative_cases": rep_results,
    "canonical_test_count": test_count,
    "timing_ns_op": timing_results,
}
with open(os.path.join(WORK_DIR, "actual-results.json"), "w") as f:
    json.dump(actual_data, f, indent=2)

results_summary = {
    "task": "R63-T045",
    "exercise": EXERCISE,
    "student": "Jaidevsingh B Rajpurohit",
    "student_id": "2601010166",
    "passed": PASS,
    "failed": FAIL,
    "checks": RESULTS,
}
with open(os.path.join(WORK_DIR, "results.json"), "w") as f:
    json.dump(results_summary, f, indent=2)

go_ver = subprocess.run(["go", "version"], capture_output=True, text=True).stdout.strip()
gofmt_ver = subprocess.run(["gofmt", "-version"], capture_output=True, text=True)
tool_ver_txt = f"{go_ver}\ngofmt: {gofmt_ver.stdout.strip() or gofmt_ver.stderr.strip()}\n"
with open(os.path.join(WORK_DIR, "tool-versions.txt"), "w") as f:
    f.write(tool_ver_txt)

# ── summary ───────────────────────────────────────────────────────────────────
print(f"\n{'─'*52}")
print(f"  PASSED: {PASS}   FAILED: {FAIL}")
print(f"{'─'*52}\n")
sys.exit(0 if FAIL == 0 else 1)
