#!/usr/bin/env python3
"""
R63-T044 check script — resistor-color-duo reference refactor
Jaidevsingh B Rajpurohit (2601010166)

Verifies that:
  1. The refactored example.go differs from the original (before) snapshot.
  2. The public API signature is unchanged: `func Value(colors []string) int`.
  3. The refactored file introduces `tens` and `ones` local variables.
  4. The refactored file contains an `Invariant:` comment in the doc comment.
  5. The refactored file is gofmt-clean.
  6. Both before and after implementations produce identical output for all 7
     canonical test cases.
  7. The learner stub (`resistor_color_duo.go`) panics (non-zero exit).
"""

import json
import os
import subprocess
import sys
import tempfile

# ── paths ──────────────────────────────────────────────────────────────────────
REPO_ROOT   = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EXERCISE    = "resistor-color-duo"
EX_DIR      = os.path.join(REPO_ROOT, "exercises", "practice", EXERCISE)
WORK_DIR    = os.path.dirname(__file__)
INPUTS_DIR  = os.path.join(WORK_DIR, "inputs")

BEFORE_SRC  = os.path.join(INPUTS_DIR, "example-before.go")
AFTER_SRC   = os.path.join(EX_DIR, ".meta", "example.go")

# ── canonical test cases (from cases_test.go) ──────────────────────────────────
TEST_CASES = [
    {"description": "Brown and black",         "input": ["brown", "black"],         "expected": 10},
    {"description": "Blue and grey",            "input": ["blue", "grey"],           "expected": 68},
    {"description": "Yellow and violet",        "input": ["yellow", "violet"],       "expected": 47},
    {"description": "White and red",            "input": ["white", "red"],           "expected": 92},
    {"description": "Orange and orange",        "input": ["orange", "orange"],       "expected": 33},
    {"description": "Ignore additional colors", "input": ["green", "brown", "orange"], "expected": 51},
    {"description": "Black and brown, one-digit","input": ["black", "brown"],        "expected": 1},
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
    print(f"  ✗  {msg}", flush=True)
    if detail:
        print(f"     {detail}", flush=True)
    RESULTS.append({"check": msg, "status": "FAIL", "detail": detail})

# ── helper: run a Go snippet in a temp dir ─────────────────────────────────────
def run_impl(impl_src: str, colors: list[str]) -> int | None:
    """
    Build a standalone `main` package in a temp dir that calls Value() and prints
    the result, then capture stdout. Returns the numeric result or None on failure.
    """
    with tempfile.TemporaryDirectory() as td:
        colors_go = ", ".join(f'"{c}"' for c in colors)
        # Strip the original package declaration and rebuild as package main
        # with an import and a main() function.
        body_lines = []
        for line in impl_src.splitlines():
            if line.startswith("package "):
                continue
            body_lines.append(line)
        body = "\n".join(body_lines)

        main_src = f"""\
package main

import "fmt"

{body}

func main() {{
\tfmt.Println(Value([]string{{{colors_go}}}))
}}
"""
        with open(os.path.join(td, "main.go"), "w") as f:
            f.write(main_src)

        result = subprocess.run(
            ["go", "run", "main.go"],
            cwd=td,
            capture_output=True,
            text=True,
            timeout=30,
        )
        for line in result.stdout.splitlines():
            line = line.strip()
            if line.lstrip("-").isdigit():
                return int(line)
        return None


# ══════════════════════════════════════════════════════════════════════════════
print("\n── R63-T044  resistor-color-duo  reference refactor ──\n")

# 1. Read source files
print("1. Source file checks")
try:
    before_src = open(BEFORE_SRC).read()
    ok("before snapshot readable")
except FileNotFoundError:
    fail("before snapshot readable", f"{BEFORE_SRC} not found")
    before_src = ""

try:
    after_src = open(AFTER_SRC).read()
    ok("after (refactored) source readable")
except FileNotFoundError:
    fail("after (refactored) source readable", f"{AFTER_SRC} not found")
    after_src = ""

# 2. Files differ
print("\n2. Diff exists")
if before_src and after_src:
    if before_src.strip() != after_src.strip():
        ok("before != after (refactor present)")
    else:
        fail("before != after (refactor present)", "files are identical — no change made")

# 3. API signature preserved
print("\n3. Public API unchanged")
sig = "func Value(colors []string) int"
for label, src in [("before", before_src), ("after", after_src)]:
    if sig in src:
        ok(f"{label} contains `{sig}`")
    else:
        fail(f"{label} contains `{sig}`")

# 4. Structural improvements in refactored file
print("\n4. Refactor content checks")
checks = [
    ("introduces `tens` local variable",   "tens := colorMap["),
    ("introduces `ones` local variable",   "ones := colorMap["),
    ("uses `tens*10 + ones` expression",   "tens*10 + ones"),
    ("contains `Invariant:` doc comment",  "Invariant:"),
]
for desc, token in checks:
    if token in after_src:
        ok(desc)
    else:
        fail(desc, f"token `{token}` not found in after source")

# 5. gofmt check
print("\n5. gofmt check")
gofmt_result = subprocess.run(
    ["gofmt", "-l", AFTER_SRC],
    capture_output=True, text=True
)
if gofmt_result.returncode == 0 and gofmt_result.stdout.strip() == "":
    ok("after source is gofmt-clean")
else:
    fail("after source is gofmt-clean", gofmt_result.stdout or gofmt_result.stderr)

# 6. Learner stub panics
print("\n6. Learner stub verification")
stub_path = os.path.join(EX_DIR, "resistor_color_duo.go")
stub_src = open(stub_path).read() if os.path.isfile(stub_path) else ""
if "panic(" in stub_src:
    ok("learner stub contains panic (unsolved)")
else:
    fail("learner stub contains panic (unsolved)", "stub appears to be solved!")

stub_result = subprocess.run(
    ["go", "test", "-run", "TestValue", "-count=1", "."],
    cwd=EX_DIR,
    capture_output=True, text=True, timeout=30,
)
if stub_result.returncode != 0:
    ok("learner stub causes test failure (rc != 0)")
else:
    fail("learner stub causes test failure (rc != 0)", "stub passed — it should panic!")

# 7. Canonical case outputs match between before and after
print("\n7. Canonical case output equivalence (7 cases)")
expected_results = []
actual_results   = []
all_match = True

for tc in TEST_CASES:
    desc    = tc["description"]
    colors  = tc["input"]
    exp_val = tc["expected"]

    before_val = run_impl(before_src, colors)
    after_val  = run_impl(after_src, colors)

    expected_results.append({"description": desc, "input": colors, "expected": exp_val})
    actual_results.append({
        "description": desc,
        "before": before_val,
        "after":  after_val,
        "expected": exp_val,
    })

    if before_val == after_val == exp_val:
        ok(f"{desc}: before={before_val} after={after_val} expected={exp_val}")
    else:
        all_match = False
        fail(f"{desc}", f"before={before_val} after={after_val} expected={exp_val}")

# ── persist artefacts ─────────────────────────────────────────────────────────
os.makedirs(WORK_DIR, exist_ok=True)

with open(os.path.join(WORK_DIR, "expected-results.json"), "w") as f:
    json.dump(expected_results, f, indent=2)

with open(os.path.join(WORK_DIR, "actual-results.json"), "w") as f:
    json.dump(actual_results, f, indent=2)

results_summary = {
    "task": "R63-T044",
    "exercise": EXERCISE,
    "student": "Jaidevsingh B Rajpurohit",
    "student_id": "2601010166",
    "passed": PASS,
    "failed": FAIL,
    "all_cases_match": all_match,
    "checks": RESULTS,
}
with open(os.path.join(WORK_DIR, "results.json"), "w") as f:
    json.dump(results_summary, f, indent=2)

# tool versions
go_ver = subprocess.run(["go", "version"], capture_output=True, text=True).stdout.strip()
gofmt_ver = subprocess.run(["gofmt", "-version"], capture_output=True, text=True)
tool_ver_txt = f"{go_ver}\ngofmt: {gofmt_ver.stdout.strip() or gofmt_ver.stderr.strip()}\n"
with open(os.path.join(WORK_DIR, "tool-versions.txt"), "w") as f:
    f.write(tool_ver_txt)

# ── summary ───────────────────────────────────────────────────────────────────
print(f"\n{'─'*50}")
print(f"  PASSED: {PASS}   FAILED: {FAIL}")
print(f"{'─'*50}\n")
sys.exit(0 if FAIL == 0 else 1)
