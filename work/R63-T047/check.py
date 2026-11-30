#!/usr/bin/env python3
# --- shared checker core (identical in each work/R63-T0xx/check.py) ---------
"""R63-T047 check: prime-factors reference and the hint's Go micro-examples.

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

SLUG = "prime-factors"
TASK = "R63-T047"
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


# --- R63-T047: prime-factors — Go-specific guidance ---------------------------
HINTS = EXERCISE / ".docs" / "hints.md"
CONSTRUCT = "[]int64{}"  # the construct the hint explains; must exist in the reference

BROKEN = """package primefactors

func Factors(n int64) []int64 { return []int64{n} }
"""


def micro_examples(hint: str) -> list[tuple[str, str]]:
    """(go source, expected output) pairs: each ```go block followed by a ```text block."""
    pairs = re.findall(r"```go\n(.*?)```\s*\n+Output:\s*\n+```text\n(.*?)```", hint, flags=re.S)
    return [(src, out) for src, out in pairs]


def run_micro_example(src: str, args) -> dict:
    with tempfile.TemporaryDirectory(prefix="pf-micro-") as tmp:
        d = Path(tmp)
        go_directive = local_go_minor() if args.local_toolchain else \
            re.search(r"(?m)^go (\S+)$", (EXERCISE / "go.mod").read_text()).group(1)
        (d / "go.mod").write_text(f"module micro\n\ngo {go_directive}\n", encoding="utf-8")
        (d / "main.go").write_text(src, encoding="utf-8")
        env = {**os.environ, **({"GOTOOLCHAIN": "local"} if args.local_toolchain else {})}
        fmt = subprocess.run(["gofmt", "-l", "main.go"], cwd=d, capture_output=True, text=True)
        p = subprocess.run(["go", "run", "."], cwd=d, capture_output=True, text=True, env=env, timeout=300)
    return {"returncode": p.returncode, "stdout": p.stdout, "stderr": p.stderr,
            "gofmt_clean": fmt.returncode == 0 and not fmt.stdout.strip()}


def main() -> int:
    args = base_args("R63-T047: prime-factors reference + hint micro-examples, run in isolation")
    chk = Checker()
    logs: dict[str, str] = {}
    files = resolve_files(EXERCISE)
    learner = files["solution"] + files["test"]
    before = sha256_files(learner)

    named = generated_descriptions(EXERCISE)
    enabled = enabled_toml_cases(EXERCISE)
    chk.check("every enabled tests.toml case is generated in cases_test.go",
              len(enabled) == len(named), len(enabled), len(named))
    ref = standard_reference_checks(chk, files, args, named, logs)
    self_tests = self_test_failure_modes(chk, files, args, BROKEN)

    reference_src = files["example"][0].read_text(encoding="utf-8")
    hint = HINTS.read_text(encoding="utf-8") if HINTS.exists() else ""
    chk.check("hints.md exists", bool(hint), True, HINTS.exists())
    chk.check(f"construct {CONSTRUCT} is present in the reference", CONSTRUCT in reference_src,
              CONSTRUCT, None)
    chk.check("reference grows the slice with append", "append(factors" in reference_src, True, None)
    chk.check(f"hint names the construct {CONSTRUCT} and append", CONSTRUCT in hint and "append" in hint,
              True, None)
    chk.check("hint links the Go language reference", "https://go.dev/ref/spec" in hint, True, None)
    chk.check("hint explains why it matters for this exercise (input 1 / no factors)",
              "input `1`" in hint and "no factors" in hint, True, None)
    chk.check("hint does not contain a full Factors solution",
              not re.search(r"func\s+Factors\s*\(", hint), "no func Factors", None)

    examples = micro_examples(hint)
    chk.check("hint has exactly two micro-examples with published output", len(examples) == 2, 2, len(examples))
    micro_results = []
    for i, (src, expected) in enumerate(examples, 1):
        res = run_micro_example(src, args)
        micro_results.append({"index": i, "expected": expected, **res})
        logs[f"micro_example_{i}.log"] = f"$ go run .\n{res['stdout']}{res['stderr']}"
        chk.check(f"micro-example {i}: gofmt-clean", res["gofmt_clean"], True, res["gofmt_clean"])
        chk.check(f"micro-example {i}: go run exits 0", res["returncode"] == 0, 0, res["returncode"])
        chk.check(f"micro-example {i}: output matches the published hint", res["stdout"] == expected,
                  expected, res["stdout"])
        chk.check(f"micro-example {i}: does not solve the exercise",
                  "func Factors" not in src and not re.search(r"\w\s*%\s*\w", src),
                  True, None)

    after = sha256_files(learner)
    chk.check("learner files unchanged (sha256 before == after)", before == after, before, after)

    write_evidence(TASK, args, {
        "exercise": str(EXERCISE.relative_to(REPO)),
        "config_files": {k: [str(p.relative_to(REPO)) for p in v] for k, v in files.items()},
        "named_cases": named,
        "enabled_toml_cases": len(enabled),
        "construct": CONSTRUCT,
        "learner_sha256": before,
        "reference_run": {k: ref[k] for k in ("command", "returncode", "cases_run", "passed", "failed")},
        "micro_examples": micro_results,
        "self_tests": self_tests,
    }, chk, logs)

    print(f"\n{len(chk.assertions) - len(chk.failed)}/{len(chk.assertions)} assertions passed; "
          f"reference ran {ref['cases_run']} cases")
    return 1 if chk.failed else 0


if __name__ == "__main__":
    sys.exit(main())
