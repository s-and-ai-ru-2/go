#!/usr/bin/env python3
"""R63-T049: run the diamond exercise against a reference without touching learner files.

Usage (from the repository root):
    python3 tools/course_checks/r63-t049.py [--reference PATH] [--run REGEX]
                                            [--local-toolchain] [--json]

What it does:
  1. Resolves the solution, test and reference paths from
     exercises/practice/diamond/.meta/config.json (no filename guessing; paths
     that escape the exercise are rejected).
  2. Records SHA-256 hashes of the learner files (solution + tests).
  3. Copies the whole exercise, dotfiles included, into a fresh temporary
     directory, which is a scratch Go module (it has its own go.mod).
  4. Overwrites the solution with the reference *only in that copy* and runs
     `go test -count=1 -json [-run REGEX] ./...` there.
  5. Counts the leaf test cases that ran, then removes the temporary
     directory and re-hashes the learner files - also when the run fails or
     is interrupted (SIGINT / SIGTERM).

Exit status:
  0    go test passed and at least one case ran
  1    go test failed, a case failed, or zero cases ran
  2    configuration error (bad config.json path, missing reference, ...)
  3    learner files changed during the run (should never happen)
  130  interrupted

`--local-toolchain` is for machines whose Go is older than the `go` directive
and cannot download the newer toolchain: it sets GOTOOLCHAIN=local and lowers
the directive inside the temporary copy only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXERCISE = REPO / "exercises" / "practice" / "diamond"


class ConfigError(Exception):
    pass


def resolve_files(exercise: Path) -> dict[str, list[Path]]:
    cfg = json.loads((exercise / ".meta" / "config.json").read_text(encoding="utf-8"))
    files = cfg.get("files") or {}
    root = exercise.resolve()
    out: dict[str, list[Path]] = {}
    for role in ("solution", "test", "example"):
        entries = files.get(role)
        if not isinstance(entries, list) or not entries:
            raise ConfigError(f"files.{role} must be a non-empty list")
        out[role] = []
        for rel in entries:
            if os.path.isabs(rel) or ".." in Path(rel).parts:
                raise ConfigError(f"files.{role}: {rel} escapes the exercise")
            p = (exercise / rel).resolve()
            if root not in p.parents:
                raise ConfigError(f"files.{role}: {rel} resolves outside the exercise")
            if not p.is_file():
                raise ConfigError(f"files.{role}: {rel} does not exist")
            out[role].append(p)
    return out


def hashes(paths: list[Path]) -> dict[str, str]:
    return {str(p.relative_to(REPO)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}


def local_go_minor(env: dict) -> str:
    v = subprocess.run(["go", "env", "GOVERSION"], capture_output=True, text=True, env=env).stdout
    m = re.match(r"go(\d+\.\d+)", v.strip())
    if not m:
        raise ConfigError(f"cannot read local Go version: {v!r}")
    return m.group(1)


def count_cases(stdout: str) -> dict:
    results: dict[str, str] = {}
    for line in stdout.splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("Test") and ev.get("Action") in ("pass", "fail", "skip"):
            results[ev["Test"]] = ev["Action"]
    leaves = [n for n in results if not any(o.startswith(n + "/") for o in results)]
    return {
        "cases_run": sum(results[n] in ("pass", "fail") for n in leaves),
        "passed": sum(results[n] == "pass" for n in leaves),
        "failed": sum(results[n] == "fail" for n in leaves),
        "skipped": sum(results[n] == "skip" for n in leaves),
        "tests": results,
    }


def _raise_interrupt(signum, _frame):
    raise KeyboardInterrupt(signal.Signals(signum).name)


def run(reference: Path | None, run_regex: str | None, local_toolchain: bool) -> dict:
    files = resolve_files(EXERCISE)
    solution = files["solution"][0]
    reference = Path(reference).resolve() if reference else files["example"][0]
    if not reference.is_file():
        raise ConfigError(f"reference not found: {reference}")
    learner = files["solution"] + files["test"]
    report: dict = {"exercise": str(EXERCISE.relative_to(REPO)),
                    "reference": str(reference), "learner_sha256_before": hashes(learner)}
    env = {**os.environ}
    if local_toolchain:
        env["GOTOOLCHAIN"] = "local"
    tmp = tempfile.mkdtemp(prefix="r63-t049-diamond-")
    report["tempdir"] = tmp
    # Announce the temp dir first so a supervisor can verify it is cleaned up.
    print(f"TEMPDIR {tmp}", flush=True)
    try:
        work = Path(tmp) / EXERCISE.name
        shutil.copytree(EXERCISE, work, symlinks=False)
        shutil.copyfile(reference, work / solution.relative_to(EXERCISE.resolve()))
        if local_toolchain:
            gomod = work / "go.mod"
            gomod.write_text(re.sub(r"(?m)^go \S+$", f"go {local_go_minor(env)}", gomod.read_text()))
        cmd = ["go", "test", "-count=1", "-json"] + (["-run", run_regex] if run_regex else []) + ["./..."]
        report["command"] = " ".join(cmd)
        proc = subprocess.run(cmd, cwd=work, capture_output=True, text=True, env=env, timeout=900)
        report["returncode"] = proc.returncode
        report.update(count_cases(proc.stdout))
        report["stderr"] = proc.stderr
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        report["tempdir_removed"] = not os.path.exists(tmp)
        report["learner_sha256_after"] = hashes(learner)
    return report


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--reference", help="reference file to test (default: files.example[0])")
    ap.add_argument("--run", dest="run_regex", help="passed to go test -run")
    ap.add_argument("--local-toolchain", action="store_true",
                    default=os.environ.get("CHECK_LOCAL_TOOLCHAIN") == "1")
    ap.add_argument("--json", action="store_true", help="print the full report as JSON on the last line")
    args = ap.parse_args(argv)

    signal.signal(signal.SIGTERM, _raise_interrupt)
    try:
        report = run(args.reference, args.run_regex, args.local_toolchain)
    except ConfigError as exc:
        print(f"CONFIG ERROR: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("INTERRUPTED: temporary copy removed", file=sys.stderr)
        return 130

    if report["learner_sha256_before"] != report["learner_sha256_after"]:
        status, rc = "learner files changed", 3
    elif report["returncode"] != 0:
        status, rc = f"go test exited with {report['returncode']}", 1
    elif report["cases_run"] == 0:
        status, rc = "zero test cases executed", 1
    elif report["failed"]:
        status, rc = f"{report['failed']} case(s) failed", 1
    else:
        status, rc = "ok", 0
    report["status"], report["exit"] = status, rc
    print(f"{'PASS' if rc == 0 else 'FAIL'}: {status}; {report['cases_run']} case(s) ran "
          f"({report['passed']} passed, {report['failed']} failed, {report['skipped']} skipped)")
    if args.json:
        print(json.dumps({k: v for k, v in report.items() if k != "stderr"}))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
