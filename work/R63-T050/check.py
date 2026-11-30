#!/usr/bin/env python3
# --- shared checker core (identical in each work/R63-T0xx/check.py) ---------
"""R63-T050 check: linked-list decision table against the exact generated cases.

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

SLUG = "linked-list"
TASK = "R63-T050"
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


# --- R63-T050: linked-list — subtle contract cases ----------------------------
def parse_cases(src: str) -> dict[str, list[tuple[str, int, int]]]:
    """description -> [(operation, value, expected)] from linked-list cases_test.go."""
    cases = {}
    for block in re.split(r"\n\t\{\n\t\tdescription: ", src)[1:]:
        desc = re.match(r'"((?:[^"\\]|\\.)*)"', block).group(1)
        ops = []
        for m in re.finditer(r"\{operation: \"(\w+)\"(?:, value: (-?\d+))?(?:, expected: (-?\d+))?\}", block):
            ops.append((m.group(1), int(m.group(2) or 0), int(m.group(3) or 0)))
        cases[desc] = ops
    return cases


def render_ops(ops: list[tuple[str, int, int]]) -> str:
    """Render a case's operations exactly as the hint's decision table shows them.

    Mirrors TestList: a result is asserted only when expected != 0 or the
    operation is Count; Delete's return value is never asserted.
    """
    parts = []
    for op, value, expected in ops:
        if op in ("Push", "Unshift", "Delete"):
            parts.append(f"{op}({value})")
        elif op == "Count" or expected != 0:
            parts.append(f"{op}() → {expected}")
        else:
            parts.append(f"{op}() → not checked")
    return ", ".join(parts)


HINTS = EXERCISE / ".docs" / "hints.md"

BROKEN = None  # built from the reference below: Count off by one

TRACE_TEST = """package linkedlist

import (
	"encoding/json"
	"fmt"
	"testing"
)

func TestR63Trace(t *testing.T) {
	out := map[string][]string{}
	for _, tc := range testCases {
		list := NewList[int]()
		var trace []string
		for _, op := range tc.operations {
			switch op.operation {
			case "Push":
				list.Push(op.value)
				trace = append(trace, fmt.Sprintf("Push(%d)", op.value))
			case "Unshift":
				list.Unshift(op.value)
				trace = append(trace, fmt.Sprintf("Unshift(%d)", op.value))
			case "Delete":
				trace = append(trace, fmt.Sprintf("Delete(%d) = %v", op.value, list.Delete(op.value)))
			case "Pop":
				v, err := list.Pop()
				trace = append(trace, fmt.Sprintf("Pop() = %d, %v", v, err))
			case "Shift":
				v, err := list.Shift()
				trace = append(trace, fmt.Sprintf("Shift() = %d, %v", v, err))
			case "Count":
				trace = append(trace, fmt.Sprintf("Count() = %d", list.Count()))
			}
		}
		out[tc.description] = trace
	}
	empty := NewList[int]()
	pv, perr := empty.Pop()
	sv, serr := empty.Shift()
	out["(outside contract) Pop and Shift on an empty list"] = []string{
		fmt.Sprintf("Pop() = %d, %v", pv, perr), fmt.Sprintf("Shift() = %d, %v", sv, serr),
		fmt.Sprintf("Delete(1) = %v", empty.Delete(1)),
	}
	b, _ := json.Marshal(out)
	fmt.Println("R63TRACE " + string(b))
}
"""


def hint_walkthrough(hint: str) -> dict[str, str]:
    """Rows of the 'Walkthrough of selected cases' table: case -> operations."""
    section = hint.split("## Walkthrough of selected cases", 1)[-1]
    rows = {}
    for line in section.splitlines():
        m = re.match(r"\|\s*(.+?)\s*\|\s*`(.+)`\s*\|\s*$", line)
        if m and not set(m.group(1)) <= set("- "):
            rows[m.group(1)] = m.group(2)
    return rows


def hint_pinned_cases(hint: str) -> list[str]:
    section = hint.split("## Decision table", 1)[-1].split("### Not specified", 1)[0]
    names = []
    for line in section.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 3 and cells[2].startswith("`"):
            names += re.findall(r"`([^`]+)`", cells[2])
    return names


def main() -> int:
    args = base_args("R63-T050: linked-list decision table vs. the exact generated cases")
    chk = Checker()
    logs: dict[str, str] = {}
    files = resolve_files(EXERCISE)
    learner = files["solution"] + files["test"]
    before = sha256_files(learner)

    cases = parse_cases((EXERCISE / "cases_test.go").read_text(encoding="utf-8"))
    named = list(cases)
    enabled = enabled_toml_cases(EXERCISE)
    chk.check("every enabled tests.toml case is generated in cases_test.go",
              sorted(c["description"] for c in enabled) == sorted(named),
              len(enabled), len(named))

    ref = standard_reference_checks(chk, files, args, named, logs)
    broken = files["example"][0].read_text(encoding="utf-8").replace(
        "var count int\n", "var count int = 1\n")
    self_tests = self_test_failure_modes(chk, files, args, broken)

    # Reproduce every case against the reference in a scratch copy, recording all results.
    with tempfile.TemporaryDirectory(prefix="linked-list-trace-") as tmp:
        copy = prepare_copy(Path(tmp), reference=files["example"][0], solution=files["solution"][0],
                            local_toolchain=args.local_toolchain)
        (copy / "zz_r63_trace_test.go").write_text(TRACE_TEST, encoding="utf-8")
        tr = run_go_test(copy, local_toolchain=args.local_toolchain, extra=["-run", "^TestR63Trace$"])
    m = re.search(r"R63TRACE (\{.*\})", tr["output"])
    trace = json.loads(m.group(1)) if m else {}
    chk.check("scratch trace of the reference ran", tr["returncode"] == 0 and bool(trace), 0, tr["returncode"])

    # Hint: walkthrough rows must match cases_test.go exactly.
    hint = HINTS.read_text(encoding="utf-8") if HINTS.exists() else ""
    chk.check("hints.md exists", bool(hint), True, HINTS.exists())
    rows = hint_walkthrough(hint)
    chk.check("walkthrough selects at least 5 cases", len(rows) >= 5, ">=5", len(rows))
    for desc, shown in rows.items():
        if not chk.check(f"walkthrough case exists in cases_test.go: {desc}", desc in cases, True, False):
            continue
        chk.check(f"walkthrough row matches the generated inputs/outcomes: {desc}",
                  shown == render_ops(cases[desc]), render_ops(cases[desc]), shown)
        # Every checked result in the row is what the reference actually returns.
        actual = trace.get(desc, [])
        exp = [f"{op}() = {e}" for op, _, e in cases[desc] if op == "Count" or (op in ("Pop", "Shift") and e)]
        got = [a.split(",")[0] for a in actual if re.match(r"(Count|Pop|Shift)\(\)", a)]
        got_checked = [g for g, (op, _, e) in zip(got, [c for c in cases[desc] if c[0] in ("Count", "Pop", "Shift")])
                       if op == "Count" or e]
        chk.check(f"reference reproduces the row's checked results: {desc}", got_checked == exp, exp, got_checked)

    pinned = hint_pinned_cases(hint)
    unknown = [p for p in pinned if p not in cases]
    chk.check("decision table cites only real case names", bool(pinned) and not unknown, [], unknown)
    chk.check("decision table has an explicit 'Not specified' section", "### Not specified" in hint, True, None)

    # The 'not specified' claims must be true of the test files.
    tests_src = "\n".join(p.read_text(encoding="utf-8") for p in files["test"])
    chk.check("no test checks a specific empty-list error (ErrEmptyList unused in tests)",
              "ErrEmptyList" not in tests_src, "absent", None)
    err_args = re.findall(r"\b(?:shift|pop)\([^,()]+,\s*([^)]+)\)", tests_src)
    chk.check("every pop/shift helper call in the tests expects a nil error",
              bool(err_args) and set(a.strip() for a in err_args) <= {"nil", "expectedErr"},
              ["nil"], sorted(set(err_args)))
    chk.check("TestList discards the error from Pop/Shift",
              "got, _ = list.Pop()" in tests_src and "got, _ = list.Shift()" in tests_src, True, None)
    chk.check("TestList never compares Delete's return value", "list.Delete(op.value)\n" in tests_src,
              True, None)
    chk.check("TestList checks a result only when expected != 0 or op is Count",
              'checkGot := op.expected != 0 || op.operation == "Count"' in tests_src, True, None)
    chk.check("hint does not contain a full solution",
              not re.search(r"func\s*\(\w+\s+\*List", hint), "no List methods", None)

    after = sha256_files(learner)
    chk.check("learner files unchanged (sha256 before == after)", before == after, before, after)

    write_evidence(TASK, args, {
        "exercise": str(EXERCISE.relative_to(REPO)),
        "config_files": {k: [str(p.relative_to(REPO)) for p in v] for k, v in files.items()},
        "named_cases": named,
        "enabled_toml_cases": len(enabled),
        "learner_sha256": before,
        "selected_cases": {d: {"expected_row": render_ops(cases[d]) if d in cases else None,
                               "hint_row": r, "reference_trace": trace.get(d)} for d, r in rows.items()},
        "reference_trace_all_cases": trace,
        "reference_run": {k: ref[k] for k in ("command", "returncode", "cases_run", "passed", "failed")},
        "self_tests": self_tests,
    }, chk, logs)

    print(f"\n{len(chk.assertions) - len(chk.failed)}/{len(chk.assertions)} assertions passed; "
          f"reference ran {ref['cases_run']} cases")
    return 1 if chk.failed else 0


if __name__ == "__main__":
    sys.exit(main())
