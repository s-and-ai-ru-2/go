#!/usr/bin/env python3
# --- shared checker core (identical in each work/R63-T0xx/check.py) ---------
"""R63-T049 check: the diamond runner on success, failure, zero-test and interrupted runs.

Isolated reference check for an Exercism Go exercise.

The checker never edits the working tree. It copies the exercise (dotfiles
included) into a temporary directory, swaps the reference solution in only
inside that copy, runs ``go test -count=1 ./...`` through ``subprocess``, and
asserts on the child's return code and on the number of test cases that ran.

Use ``--local-toolchain`` only when the installed Go is older than the
exercise's ``go`` directive and the newer toolchain cannot be downloaded: it
sets GOTOOLCHAIN=local and lowers the ``go`` directive *in the temporary copy
only*. The evidence file records when this was used.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

SLUG = "diamond"
TASK = "R63-T049"
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
EXERCISE = REPO / "exercises" / "practice" / SLUG


class ConfigError(Exception):
    """Raised when .meta/config.json declares an unusable path."""


def resolve_files(exercise: Path) -> dict[str, list[Path]]:
    """Read the `files` object of .meta/config.json and resolve every path.

    Rejects absolute paths, parent-directory traversal (also via symlinks)
    and files that do not exist.
    """
    cfg_path = exercise / ".meta" / "config.json"
    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigError(f"missing config: {cfg_path}") from exc
    files = cfg.get("files")
    if not isinstance(files, dict):
        raise ConfigError("config.json has no `files` object")
    root = exercise.resolve()
    out: dict[str, list[Path]] = {}
    for role in ("solution", "test", "example"):
        entries = files.get(role)
        if not isinstance(entries, list) or not entries:
            raise ConfigError(f"`files.{role}` must be a non-empty list")
        resolved = []
        for rel in entries:
            if not isinstance(rel, str) or not rel:
                raise ConfigError(f"`files.{role}` has a non-string entry: {rel!r}")
            if os.path.isabs(rel) or ".." in Path(rel).parts:
                raise ConfigError(f"`files.{role}` entry escapes the exercise: {rel}")
            p = (exercise / rel).resolve()
            if root != p and root not in p.parents:
                raise ConfigError(f"`files.{role}` entry resolves outside the exercise: {rel}")
            if not p.is_file():
                raise ConfigError(f"`files.{role}` entry does not exist: {rel}")
            resolved.append(p)
        out[role] = resolved
    return out


def sha256_files(paths: list[Path]) -> dict[str, str]:
    return {
        str(p.relative_to(REPO)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(paths)
    }


def enabled_toml_cases(exercise: Path) -> list[dict]:
    data = tomllib.loads((exercise / ".meta" / "tests.toml").read_text(encoding="utf-8"))
    cases = []
    for uuid, entry in data.items():
        if entry.get("include", True) is False:
            continue
        cases.append({"uuid": uuid, **entry})
    return cases


def generated_descriptions(exercise: Path, field: str = "description") -> list[str]:
    """Descriptions of the generated cases in cases_test.go (the named cases)."""
    src = (exercise / "cases_test.go").read_text(encoding="utf-8")
    return re.findall(rf'^\s*{field}:\s*"((?:[^"\\]|\\.)*)"', src, flags=re.M)


def go_subtest_name(description: str) -> str:
    # testing.rewrite: spaces become underscores; printable chars kept.
    return description.replace(" ", "_")


def tool_versions() -> dict[str, str]:
    def run(cmd):
        try:
            return subprocess.run(cmd, capture_output=True, text=True, cwd=REPO,
                                  env={**os.environ, "GOTOOLCHAIN": "local"}).stdout.strip()
        except FileNotFoundError:
            return "not installed"
    return {
        "go": run(["go", "version"]),
        "gofmt": "bundled with go",
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "git_head": run(["git", "rev-parse", "HEAD"]),
    }


def local_go_minor() -> str:
    out = subprocess.run(["go", "env", "GOVERSION"], capture_output=True, text=True,
                         env={**os.environ, "GOTOOLCHAIN": "local"}).stdout.strip()
    m = re.match(r"go(\d+\.\d+)", out)
    if not m:
        raise RuntimeError(f"cannot parse local Go version from {out!r}")
    return m.group(1)


def prepare_copy(tmp: Path, *, reference: Path | None, solution: Path | None,
                 local_toolchain: bool, exercise: Path = None) -> Path:
    """Copy the exercise (dotfiles included) and optionally swap in a reference."""
    exercise = exercise or EXERCISE
    dst = tmp / exercise.name
    shutil.copytree(exercise, dst, symlinks=False)
    if reference is not None:
        assert solution is not None
        shutil.copyfile(reference, dst / solution.relative_to(exercise.resolve()))
    if local_toolchain:
        gomod = dst / "go.mod"
        text = gomod.read_text(encoding="utf-8")
        gomod.write_text(re.sub(r"(?m)^go \d+\.\d+(\.\d+)?$", f"go {local_go_minor()}", text),
                         encoding="utf-8")
    return dst


def run_go_test(pkg_dir: Path, *, local_toolchain: bool, extra: list[str] | None = None,
                timeout: int = 600) -> dict:
    """Run `go test -count=1 [-json] ./...` and count the cases that executed."""
    cmd = ["go", "test", "-count=1", "-json", *(extra or []), "./..."]
    env = {**os.environ}
    if local_toolchain:
        env["GOTOOLCHAIN"] = "local"
    proc = subprocess.run(cmd, cwd=pkg_dir, capture_output=True, text=True,
                          env=env, timeout=timeout)
    results: dict[str, str] = {}
    text_out: list[str] = []
    for line in proc.stdout.splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            text_out.append(line + "\n")
            continue
        if ev.get("Action") == "output":
            text_out.append(ev.get("Output", ""))  # may be a fragment of a long line
        if ev.get("Test") and ev.get("Action") in ("pass", "fail", "skip"):
            results[ev["Test"]] = ev["Action"]
    names = list(results)
    leaves = [n for n in names if not any(o.startswith(n + "/") for o in names)]
    return {
        "command": " ".join(cmd),
        "returncode": proc.returncode,
        "tests": results,
        "leaf_cases": leaves,
        "cases_run": sum(1 for n in leaves if results[n] in ("pass", "fail")),
        "passed": sum(1 for n in leaves if results[n] == "pass"),
        "failed": sum(1 for n in leaves if results[n] == "fail"),
        "skipped": sum(1 for n in leaves if results[n] == "skip"),
        "output": "".join(text_out) + (proc.stderr or ""),
    }


def verdict(run: dict) -> list[str]:
    """Problems with a reference run; an empty list means the run is good."""
    problems = []
    if run["returncode"] != 0:
        problems.append(f"go test exited with {run['returncode']}")
    if run["cases_run"] == 0:
        problems.append("zero test cases executed")
    if run["failed"]:
        problems.append(f"{run['failed']} case(s) failed")
    return problems


class Checker:
    def __init__(self) -> None:
        self.assertions: list[dict] = []

    def check(self, name: str, ok: bool, expected=None, actual=None) -> bool:
        self.assertions.append({"name": name, "ok": bool(ok),
                                "expected": expected, "actual": actual})
        print(f"[{'PASS' if ok else 'FAIL'}] {name}"
              + ("" if ok else f"\n        expected: {expected!r}\n        actual:   {actual!r}"))
        return bool(ok)

    @property
    def failed(self) -> list[dict]:
        return [a for a in self.assertions if not a["ok"]]


def base_args(description: str) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument("--local-toolchain", action="store_true",
                    default=os.environ.get("CHECK_LOCAL_TOOLCHAIN") == "1",
                    help="use the installed Go and lower the go directive in the temp copy only")
    ap.add_argument("--no-write", action="store_true",
                    help="do not write evidence files into work/")
    return ap.parse_args()


def write_evidence(task: str, args, inputs: dict, chk: Checker, extra_logs: dict[str, str]) -> None:
    if args.no_write:
        return
    evidence = {
        "task": task,
        "generated_at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "tool_versions": tool_versions(),
        "local_toolchain_override": bool(args.local_toolchain),
        "inputs": inputs,
        "assertions": chk.assertions,
        "result": "PASS" if not chk.failed else "FAIL",
    }
    (HERE / "evidence.json").write_text(json.dumps(evidence, indent=2, default=str) + "\n", encoding="utf-8")
    for name, text in extra_logs.items():
        (HERE / name).write_text(text.rstrip("\n") + "\n", encoding="utf-8")


def standard_reference_checks(chk: Checker, files: dict, args, named: list[str],
                              logs: dict[str, str]) -> dict:
    """Reference passes every named + enabled case; the learner stub stays unsolved."""
    solution, reference = files["solution"][0], files["example"][0]
    with tempfile.TemporaryDirectory(prefix=f"{SLUG}-ref-") as tmp:
        copy = prepare_copy(Path(tmp), reference=reference, solution=solution,
                            local_toolchain=args.local_toolchain)
        ref = run_go_test(copy, local_toolchain=args.local_toolchain)
    logs["go_test_reference.log"] = f"$ {ref['command']}\n{ref['output']}"
    chk.check("reference: go test exit code is 0", ref["returncode"] == 0, 0, ref["returncode"])
    chk.check("reference: at least one case executed", ref["cases_run"] > 0, ">0", ref["cases_run"])
    chk.check("reference: no failing cases", ref["failed"] == 0, 0, ref["failed"])
    print(f"        reference run executed {ref['cases_run']} case(s): "
          f"{ref['passed']} passed, {ref['failed']} failed, {ref['skipped']} skipped")
    passed = {n.split("/", 1)[1] for n, r in ref["tests"].items() if "/" in n and r == "pass"}
    missing = [d for d in named if go_subtest_name(d) not in passed]
    chk.check(f"reference: all {len(named)} named cases passed",
              not missing, [], missing)

    with tempfile.TemporaryDirectory(prefix=f"{SLUG}-stub-") as tmp:
        copy = prepare_copy(Path(tmp), reference=None, solution=None,
                            local_toolchain=args.local_toolchain)
        stub = run_go_test(copy, local_toolchain=args.local_toolchain)
    chk.check("learner stub is still unsolved (its go test run fails)",
              stub["returncode"] != 0, "non-zero", stub["returncode"])
    return ref


def self_test_failure_modes(chk: Checker, files: dict, args, broken_reference_src: str) -> dict:
    """Prove the verdict catches a zero-test run and a failing child process."""
    solution, reference = files["solution"][0], files["example"][0]
    with tempfile.TemporaryDirectory(prefix=f"{SLUG}-zero-") as tmp:
        copy = prepare_copy(Path(tmp), reference=reference, solution=solution,
                            local_toolchain=args.local_toolchain)
        zero = run_go_test(copy, local_toolchain=args.local_toolchain, extra=["-run", "^$"])
    chk.check("self-test: zero-test run is rejected", "zero test cases executed" in verdict(zero),
              "rejected", verdict(zero) or "accepted")
    with tempfile.TemporaryDirectory(prefix=f"{SLUG}-broken-") as tmp:
        copy = prepare_copy(Path(tmp), reference=reference, solution=solution,
                            local_toolchain=args.local_toolchain)
        (copy / solution.name).write_text(broken_reference_src, encoding="utf-8")
        broken = run_go_test(copy, local_toolchain=args.local_toolchain)
    chk.check("self-test: failing reference gives non-zero child exit and is rejected",
              broken["returncode"] != 0 and bool(verdict(broken)),
              "non-zero + rejected", {"returncode": broken["returncode"], "verdict": verdict(broken)})
    return {"zero_run_cases": zero["cases_run"], "broken_returncode": broken["returncode"],
            "broken_failed_cases": broken["failed"]}
# --- end of shared checker core ----------------------------------------------


# --- R63-T049: diamond — run without altering learner files -------------------
import signal
import time

RUNNER = REPO / "tools" / "course_checks" / "r63-t049.py"
DOC = REPO / "docs" / "maintenance" / "diamond.md"

BROKEN = """package diamond

func Gen(char byte) (string, error) { return "A", nil }
"""


def runner(args, *extra: str) -> dict:
    cmd = [sys.executable, str(RUNNER), "--json", *extra]
    if args.local_toolchain:
        cmd.append("--local-toolchain")
    p = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True, timeout=900)
    lines = p.stdout.strip().splitlines()
    tempdir = next((l.split(" ", 1)[1] for l in lines if l.startswith("TEMPDIR ")), None)
    try:
        report = json.loads(lines[-1])
    except (IndexError, json.JSONDecodeError):
        report = {}
    return {"cmd": " ".join(cmd[1:]), "exit": p.returncode, "tempdir": tempdir,
            "report": report, "stdout": p.stdout, "stderr": p.stderr}


def interrupted_run(args, sig=signal.SIGINT, attempts: int = 3) -> dict:
    """Start the runner, interrupt it as soon as it has created its temp dir."""
    cmd = [sys.executable, str(RUNNER)] + (["--local-toolchain"] if args.local_toolchain else [])
    for attempt in range(1, attempts + 1):
        p = subprocess.Popen(cmd, cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        first = p.stdout.readline()
        tempdir = first.split(" ", 1)[1].strip() if first.startswith("TEMPDIR ") else None
        p.send_signal(sig)
        out, err = p.communicate(timeout=300)
        if p.returncode != 0 or attempt == attempts:  # finished before the signal? try again
            break
        time.sleep(0.1)
    return {"cmd": " ".join(cmd[1:]) + f"  (+{sig.name})", "exit": p.returncode, "tempdir": tempdir,
            "attempts": attempt, "stdout": first + out, "stderr": err}


def main() -> int:
    args = base_args("R63-T049: diamond isolated runner — success, failure, zero-test and interrupt")
    chk = Checker()
    logs: dict[str, str] = {}
    files = resolve_files(EXERCISE)
    learner = files["solution"] + files["test"]
    baseline = sha256_files(learner)
    scenarios = []

    def record(name: str, res: dict, want_exit: int, want_cases=None):
        after = sha256_files(learner)
        scenarios.append({"scenario": name, "command": res["cmd"], "expected_exit": want_exit,
                          "actual_exit": res["exit"], "tempdir": res["tempdir"],
                          "tempdir_exists_after": bool(res["tempdir"]) and os.path.exists(res["tempdir"]),
                          "cases_run": res.get("report", {}).get("cases_run"),
                          "learner_hashes_unchanged": after == baseline})
        logs[f"runner_{name.replace(' ', '_')}.log"] = f"$ python3 {res['cmd']}\n{res['stdout']}{res['stderr']}"
        chk.check(f"{name}: runner exit status is {want_exit}", res["exit"] == want_exit, want_exit, res["exit"])
        if want_cases is not None:
            label, pred = want_cases
            got = res["report"].get("cases_run")
            chk.check(f"{name}: cases reported {label}", pred(got), label, got)
        chk.check(f"{name}: temporary directory cleaned up",
                  bool(res["tempdir"]) and not os.path.exists(res["tempdir"]), "removed", res["tempdir"])
        chk.check(f"{name}: learner hashes unchanged", after == baseline, baseline, after)

    # 1. Real reference: passes, >0 cases.
    ok = runner(args)
    record("real reference", ok, 0, ("> 0", lambda n: bool(n) and n > 0))
    named = generated_descriptions(EXERCISE)
    passed = {n.split("/", 1)[1] for n, r in ok["report"].get("tests", {}).items() if "/" in n and r == "pass"}
    missing = [d for d in named if go_subtest_name(d) not in passed]
    chk.check(f"real reference: all {len(named)} named cases passed", not missing, [], missing)
    chk.check("real reference: every enabled tests.toml case is generated",
              len(enabled_toml_cases(EXERCISE)) == len(named), len(named), len(enabled_toml_cases(EXERCISE)))
    chk.check("real reference: all property-based tests passed too",
              ok["report"].get("failed") == 0 and ok["report"].get("passed") == ok["report"].get("cases_run"),
              "all passed", ok["report"].get("failed"))

    # 2. Deliberately failing reference (kept outside the repo).
    with tempfile.TemporaryDirectory(prefix="diamond-broken-ref-") as tmp:
        bad = Path(tmp) / "broken_example.go"
        bad.write_text(BROKEN, encoding="utf-8")
        fail = runner(args, "--reference", str(bad))
    record("failing reference", fail, 1, ("> 0", lambda n: bool(n) and n > 0))
    chk.check("failing reference: failures are counted and propagated",
              (fail["report"].get("failed") or 0) > 0, ">0 failed", fail["report"].get("failed"))

    # 3. Empty test selection.
    zero = runner(args, "--run", "^$")
    record("empty test selection", zero, 1, ("= 0", lambda n: n == 0))
    chk.check("empty test selection: reported as a zero-test run",
              zero["report"].get("status") == "zero test cases executed", "zero test cases executed",
              zero["report"].get("status"))

    # 4. Interrupted runs (SIGINT and SIGTERM).
    for sig in (signal.SIGINT, signal.SIGTERM):
        record(f"interrupted {sig.name}", interrupted_run(args, sig), 130)

    # 5. Learner stub is still unsolved (direct go test on an untouched copy).
    with tempfile.TemporaryDirectory(prefix="diamond-stub-") as tmp:
        copy = prepare_copy(Path(tmp), reference=None, solution=None, local_toolchain=args.local_toolchain)
        stub = run_go_test(copy, local_toolchain=args.local_toolchain)
    chk.check("learner stub is still unsolved (its go test run fails)", stub["returncode"] != 0,
              "non-zero", stub["returncode"])

    # 6. Documentation.
    doc = DOC.read_text(encoding="utf-8") if DOC.exists() else ""
    chk.check("docs/maintenance/diamond.md exists", bool(doc), True, DOC.exists())
    chk.check("doc gives the runner command", "python3 tools/course_checks/r63-t049.py" in doc, True, None)
    chk.check("doc lists tool requirements (Go, gofmt, Python 3)",
              all(s in doc for s in ("Go", "gofmt", "Python 3")), True, None)
    chk.check("doc documents every runner exit status", all(f"| `{c}`" in doc for c in (0, 1, 2, 3, 130)),
              True, None)

    final = sha256_files(learner)
    chk.check("learner files unchanged across the whole check", final == baseline, baseline, final)

    write_evidence(TASK, args, {
        "exercise": str(EXERCISE.relative_to(REPO)),
        "config_files": {k: [str(p.relative_to(REPO)) for p in v] for k, v in files.items()},
        "named_cases": named,
        "learner_sha256": baseline,
        "broken_reference_source": BROKEN,
        "scenarios": scenarios,
    }, chk, logs)

    print(f"\n{len(chk.assertions) - len(chk.failed)}/{len(chk.assertions)} assertions passed; "
          f"real reference ran {ok['report'].get('cases_run')} cases")
    return 1 if chk.failed else 0


if __name__ == "__main__":
    sys.exit(main())
