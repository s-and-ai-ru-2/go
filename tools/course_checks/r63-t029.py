#!/usr/bin/env python3
"""Isolated test runner for exercises/practice/roman-numerals."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "roman-numerals"

SUBTEST_PASS_RE = re.compile(r"^\s*--- PASS: (Test\w+/\S+)", re.MULTILINE)
SUBTEST_FAIL_RE = re.compile(r"^\s*--- FAIL: (Test\w+/\S+)", re.MULTILINE)


def hash_learner_files(exercise_dir: Path, config: dict) -> dict[str, str]:
    """Compute SHA-256 digests of learner-facing files in exercise_dir."""
    rel_paths = list(config["files"]["solution"]) + list(config["files"]["test"]) + ["go.mod"]
    digests: dict[str, str] = {}
    for rel in rel_paths:
        target = exercise_dir / rel
        digests[rel] = hashlib.sha256(target.read_bytes()).hexdigest()
    return digests


def run_isolated(
    exercise_dir: Path = EXERCISE_DIR,
    candidate_override: Path | None = None,
    run_filter: str | None = None,
    simulate_interrupt: bool = False,
) -> dict:
    """Copy exercise into a temp dir, substitute reference, run go test, and clean up."""
    config = json.loads((exercise_dir / ".meta" / "config.json").read_text(encoding="utf-8"))
    solution_rel = config["files"]["solution"][0]
    example_rel = config["files"]["example"][0]

    hashes_before = hash_learner_files(exercise_dir, config)
    hashes_after: dict[str, str] = {}
    tmp_dir = Path(tempfile.mkdtemp(prefix="r63_t029_"))
    interrupted = False
    proc_rc = None
    passed: list[str] = []
    failed: list[str] = []
    stdout = ""
    stderr = ""
    failure_reason: str | None = None

    try:
        copy_dir = tmp_dir / "exercise"
        shutil.copytree(exercise_dir, copy_dir, symlinks=True)

        source_ref = candidate_override if candidate_override is not None else (copy_dir / example_rel)
        shutil.copyfile(source_ref, copy_dir / solution_rel)

        if simulate_interrupt:
            raise KeyboardInterrupt("Simulated interruption mid-run")

        cmd = ["go", "test", "-v", "-count=1"]
        if run_filter:
            cmd.extend(["-run", run_filter])
        cmd.append("./...")

        proc = subprocess.run(cmd, cwd=str(copy_dir), capture_output=True, text=True, check=False)
        proc_rc = proc.returncode
        stdout = proc.stdout
        stderr = proc.stderr
        passed = SUBTEST_PASS_RE.findall(stdout)
        failed = SUBTEST_FAIL_RE.findall(stdout)

        if proc_rc != 0:
            failure_reason = "nonzero_exit"
        elif len(passed) == 0 and len(failed) == 0:
            failure_reason = "zero_tests"
        elif len(failed) > 0:
            failure_reason = "test_failed"
    except KeyboardInterrupt:
        interrupted = True
        failure_reason = "interrupted"
    finally:
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir)
        hashes_after = hash_learner_files(exercise_dir, config)

    temp_cleaned = not tmp_dir.exists()
    hashes_identical = hashes_before == hashes_after
    if not hashes_identical:
        raise RuntimeError("Learner files were modified during isolated run!")

    return {
        "ok": failure_reason is None and temp_cleaned and hashes_identical,
        "failure_reason": failure_reason,
        "interrupted": interrupted,
        "returncode": proc_rc,
        "executed_count": len(passed) + len(failed),
        "passed_count": len(passed),
        "failed_count": len(failed),
        "temp_dir": str(tmp_dir),
        "temp_cleaned": temp_cleaned,
        "hashes_before": hashes_before,
        "hashes_after": hashes_after,
        "hashes_identical": hashes_identical,
        "stdout": stdout,
        "stderr": stderr,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Isolated runner for roman-numerals.")
    parser.add_argument("--candidate", type=Path, default=None, help="Optional reference Go file override")
    parser.add_argument("--run-filter", type=str, default=None, help="Optional -run regex passed to go test")
    parser.add_argument("--simulate-interrupt", action="store_true", help="Simulate KeyboardInterrupt mid-run")
    args = parser.parse_args()

    res = run_isolated(
        candidate_override=args.candidate,
        run_filter=args.run_filter,
        simulate_interrupt=args.simulate_interrupt,
    )
    print(
        f"executed={res['executed_count']} passed={res['passed_count']} "
        f"failed={res['failed_count']} rc={res['returncode']} "
        f"temp_cleaned={res['temp_cleaned']} hashes_identical={res['hashes_identical']}"
    )
    if not res["ok"]:
        print(f"FAILED: {res['failure_reason']}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
