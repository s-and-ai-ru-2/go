import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / "work" / "R63-T024"
EXERCISE = ROOT / "exercises" / "practice" / "ledger"
INPUTS = TASK / "inputs"
ACTUAL = TASK / "actual"
EXPECTED = TASK / "expected"

ACTUAL.mkdir(parents=True, exist_ok=True)
EXPECTED.mkdir(parents=True, exist_ok=True)

config = json.loads((EXERCISE / ".meta" / "config.json").read_text())
solution_name = config["files"]["solution"][0]
example_name = config["files"]["example"][0]

solution_path = EXERCISE / solution_name
example_path = EXERCISE / example_name

original_example = INPUTS / "example-before.go"
learner_before = INPUTS / "learner-ledger-before.go"

assert original_example.exists(), "Saved original reference is missing."
assert learner_before.exists(), "Saved learner solution is missing."

# Preserve the exercise inputs needed to reproduce this check.
for relative in [
    ".meta/config.json",
    ".meta/tests.toml",
    ".docs/instructions.md",
    "go.mod",
    *config["files"]["test"],
]:
    source = EXERCISE / relative
    destination = INPUTS / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)

assert solution_path.read_bytes() == learner_before.read_bytes(), (
    "Learner solution was modified."
)

def run_reference(reference_source, label, temp_root):
    scratch = temp_root / label
    shutil.copytree(EXERCISE, scratch)

    scratch_solution = scratch / solution_name
    shutil.copy2(reference_source, scratch_solution)

    result = subprocess.run(
        ["go", "test", "-count=1", "-v", "./..."],
        cwd=scratch,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )

    (ACTUAL / f"{label}.txt").write_text(result.stdout)

    run_names = re.findall(r"^=== RUN\s+(\S+)", result.stdout, re.MULTILINE)
    leaf_tests = [
        name for name in run_names
        if name not in ("TestFormatLedgerSuccess", "TestFormatLedgerFailure")
    ]

    if result.returncode != 0:
        raise AssertionError(
            f"{label}: go test failed with exit code {result.returncode}"
        )

    if not leaf_tests:
        raise AssertionError(f"{label}: zero tests were executed.")

    if "PASS" not in result.stdout:
        raise AssertionError(f"{label}: PASS marker missing.")

    return leaf_tests

go_version = subprocess.run(
    ["go", "version"], text=True, capture_output=True, check=True
).stdout.strip()

tool_info = f"{go_version}\nPython {sys.version.split()[0]}\n"
(TASK / "tool-versions.txt").write_text(tool_info)

with tempfile.TemporaryDirectory(prefix="R63-T024-") as temporary:
    temp_root = Path(temporary)

    original_count = run_reference(
        original_example, "original", temp_root
    )
    refactored_count = run_reference(
        example_path, "refactored", temp_root
    )

if original_count != refactored_count:
    raise AssertionError(
        f"Executed test cases differ between original and refactored references: "
        f"{original_count} vs {refactored_count}"
    )

if len(original_count) != 18:
    raise AssertionError(
        f"Expected 18 test cases, but found {original_count}."
    )

if solution_path.read_bytes() != learner_before.read_bytes():
    raise AssertionError("Learner solution changed during the check.")

expected_text = (
    f"Expected executed test cases: 18\n"
    f"Original reference: {len(original_count)}\n"
    f"Refactored reference: {len(refactored_count)}\n"
    "Executed test names:\n" + "\n".join(original_count) + "\n"
)
(EXPECTED / "test-count.txt").write_text(expected_text)

checks = [
    "PASS: original reference passed all 18 test cases.",
    "PASS: refactored reference passed all 18 test cases.",
    "PASS: original and refactored test counts match.",
    "PASS: learner solution was not modified.",
]
(TASK / "checks.txt").write_text("\n".join(checks) + "\n")

print("\n".join(checks))
