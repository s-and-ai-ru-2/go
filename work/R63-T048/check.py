#!/usr/bin/env python3
# --- shared checker core (identical in each work/R63-T0xx/check.py) ---------
"""R63-T048 check: triangle config paths, invalid fixtures and isolated reference run.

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

SLUG = "triangle"
TASK = "R63-T048"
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


# --- R63-T048: triangle — maintained-file map ---------------------------------
import importlib.util

TOOL = REPO / "tools" / "course_checks" / "r63-t048.py"
DOC = REPO / "docs" / "maintenance" / "triangle.md"

BROKEN = """package triangle

type Kind string

const (
	Equ Kind = "equilateral"
	Iso Kind = "isosceles"
	Sca Kind = "scalene"
	NaT Kind = "not a triangle"
)

func KindFromSides(a, b, c float64) Kind { return Sca }
"""


def load_tool():
    spec = importlib.util.spec_from_file_location("r63_t048", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def triangle_descriptions() -> list[str]:
    src = (EXERCISE / "triangle_test.go").read_text(encoding="utf-8")
    return re.findall(r'\{description:\s*"((?:[^"\\]|\\.)*)"', src)


# Each fixture: (name, mutation applied to a temp copy, substring the problem must contain)
def _drop_reference(d: Path) -> None:
    (d / ".meta" / "example.go").unlink()


def _drop_test(d: Path) -> None:
    (d / "triangle_test.go").unlink()


def _outside_path(d: Path) -> None:
    cfg = json.loads((d / ".meta" / "config.json").read_text())
    cfg["files"]["example"] = ["../grains/.meta/example.go"]
    (d / ".meta" / "config.json").write_text(json.dumps(cfg, indent=2))


FIXTURES = [
    ("missing reference", _drop_reference, "files.example: .meta/example.go does not exist"),
    ("missing test", _drop_test, "files.test: triangle_test.go does not exist"),
    ("path outside the exercise", _outside_path, "files.example: ../grains/.meta/example.go escapes"),
]


def main() -> int:
    args = base_args("R63-T048: triangle config/path checks + isolated reference run")
    chk = Checker()
    logs: dict[str, str] = {}
    tool = load_tool()

    # 1. Real metadata passes the standalone tool.
    declared, problems = tool.validate(EXERCISE)
    chk.check("real config.json passes tools/course_checks/r63-t048.py", not problems, [], problems)
    files = resolve_files(EXERCISE)
    learner = files["solution"] + files["test"]
    before = sha256_files(learner)

    # 2. Three invalid fixtures each fail for their intended reason.
    fixture_results = []
    for name, mutate, reason in FIXTURES:
        with tempfile.TemporaryDirectory(prefix="triangle-fixture-") as tmp:
            # place the copy next to a sibling so "../grains" would exist if followed
            (Path(tmp) / "grains" / ".meta").mkdir(parents=True)
            (Path(tmp) / "grains" / ".meta" / "example.go").write_text("package grains\n")
            copy = Path(tmp) / "triangle"
            shutil.copytree(EXERCISE, copy)
            mutate(copy)
            _, fx_problems = tool.validate(copy)
        fixture_results.append({"fixture": name, "expected_reason": reason, "problems": fx_problems})
        chk.check(f"fixture '{name}' is rejected for its intended reason",
                  any(reason in p for p in fx_problems), reason, fx_problems)

    # 3. Isolated go test of the reference; learner stub stays unsolved.
    named = triangle_descriptions()
    enabled = enabled_toml_cases(EXERCISE)
    ref = standard_reference_checks(chk, files, args, named, logs)
    chk.check("TestKindsNotEqual ran and passed", ref["tests"].get("TestKindsNotEqual") == "pass",
              "pass", ref["tests"].get("TestKindsNotEqual"))
    self_tests = self_test_failure_modes(chk, files, args, BROKEN)

    # 4. The maintenance document names the real paths and separates generated files.
    doc = DOC.read_text(encoding="utf-8") if DOC.exists() else ""
    chk.check("docs/maintenance/triangle.md exists", bool(doc), True, DOC.exists())
    for role in ("solution", "test", "example"):
        for rel in declared.get(role, []):
            chk.check(f"doc names the real {role} path `{rel}`", f"`{rel}`" in doc, rel, None)
    chk.check("doc distinguishes generated from hand-maintained files",
              "**Generated**" in doc and "Hand-maintained" in doc, True, None)
    chk.check("doc states the enabled tests.toml count", f"{len(enabled)} enabled" in doc,
              f"{len(enabled)} enabled", None)
    chk.check("doc states the table-case count", f"{len(named)} table cases" in doc,
              f"{len(named)} table cases", None)
    chk.check("doc gives the reproducible validation commands",
              "python3 tools/course_checks/r63-t048.py" in doc and "python3 work/R63-T048/check.py" in doc,
              True, None)

    after = sha256_files(learner)
    chk.check("learner files unchanged (sha256 before == after)", before == after, before, after)

    write_evidence(TASK, args, {
        "exercise": str(EXERCISE.relative_to(REPO)),
        "declared_files": declared,
        "named_cases": named,
        "enabled_toml_cases": len(enabled),
        "learner_sha256": before,
        "fixtures": fixture_results,
        "reference_run": {k: ref[k] for k in ("command", "returncode", "cases_run", "passed", "failed")},
        "self_tests": self_tests,
    }, chk, logs)

    print(f"\n{len(chk.assertions) - len(chk.failed)}/{len(chk.assertions)} assertions passed; "
          f"reference ran {ref['cases_run']} cases")
    return 1 if chk.failed else 0


if __name__ == "__main__":
    sys.exit(main())
