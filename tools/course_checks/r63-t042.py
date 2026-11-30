#!/usr/bin/env python3
"""Reusable check for R63-T042: twelve-days test-generation/sync round trip."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EXERCISE_REL = Path("exercises/practice/twelve-days")
EXERCISE_DIR = ROOT / EXERCISE_REL

ANCHOR_UUIDS = {
    "da8b9013-b1e8-49df-b6ef-ddec0219e398": "recites first three verses of the song",
    "c095af0d-3137-4653-ad32-bfb899eda24c": "recites three verses from the middle of the song",
    "20921bc9-cc52-4627-80b3-198cbbfcf9b7": "recites the whole song",
}


def run_cmd(cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, check=False, env=env)


def find_problem_specifications() -> Path | None:
    candidates = [
        ROOT.parent / "problem-specifications",
        Path.home() / "Library/Caches/exercism/configlet/problem-specifications",
        Path.home() / ".cache/exercism/configlet/problem-specifications",
    ]
    for c in candidates:
        if c.is_dir() and (c / "exercises/twelve-days/canonical-data.json").is_file():
            return c
    return None


def normalize_generated_header(text: str) -> str:
    """Strip generated commit/timestamp header lines for deterministic comparison."""
    lines = []
    for line in text.splitlines():
        trimmed = line.strip()
        if trimmed.startswith("// Commit:") or trimmed.startswith("// Source:") or trimmed.startswith("# Generated at"):
            continue
        lines.append(line)
    return "\n".join(lines).strip()


def parse_go_test_json(stdout: str) -> tuple[list[str], list[str], list[str]]:
    run_tests: list[str] = []
    passed: list[str] = []
    failed: list[str] = []
    for raw in stdout.splitlines():
        raw = raw.strip()
        if not raw:
            continue
        try:
            ev = json.loads(raw)
        except json.JSONDecodeError:
            continue
        test_name = ev.get("Test")
        action = ev.get("Action")
        if not test_name:
            continue
        if action == "run":
            run_tests.append(test_name)
        elif action == "pass":
            passed.append(test_name)
        elif action == "fail":
            failed.append(test_name)
    return run_tests, passed, failed


def run_verification(repo_root: Path = ROOT) -> dict[str, Any]:
    ex_dir = repo_root / EXERCISE_REL
    config_path = ex_dir / ".meta/config.json"
    tests_toml_path = ex_dir / ".meta/tests.toml"
    gen_go_path = ex_dir / ".meta/gen.go"
    cases_test_path = ex_dir / "cases_test.go"

    assert config_path.is_file(), f"Missing config.json at {config_path}"
    assert tests_toml_path.is_file(), f"Missing tests.toml at {tests_toml_path}"
    assert gen_go_path.is_file(), f"Missing gen.go at {gen_go_path}"
    assert cases_test_path.is_file(), f"Missing cases_test.go at {cases_test_path}"

    config = json.loads(config_path.read_text(encoding="utf-8"))
    files_cfg = config.get("files", {})
    solution_files = files_cfg.get("solution", [])
    test_files = files_cfg.get("test", [])
    example_files = files_cfg.get("example", [])

    assert solution_files, "config.json has empty files.solution"
    assert test_files, "config.json has empty files.test"
    assert example_files, "config.json has empty files.example"

    # 1. Validate tests.toml entries and anchor cases
    toml_text = tests_toml_path.read_text(encoding="utf-8")
    toml_data = tomllib.loads(toml_text)
    entries = [(k, v) for k, v in toml_data.items() if isinstance(v, dict) and "description" in v]
    assert len(entries) == 15, f"Expected 15 canonical entries, got {len(entries)}"

    for uuid, desc in ANCHOR_UUIDS.items():
        assert uuid in toml_data, f"Anchor UUID {uuid} missing from tests.toml"
        assert toml_data[uuid]["description"] == desc, (
            f"Anchor UUID {uuid} description mismatch: {toml_data[uuid]['description']!r} != {desc!r}"
        )
        comment = toml_data[uuid].get("comment", "").strip()
        assert comment, f"Anchor UUID {uuid} must have a non-empty comment rationale"

    ps_dir = find_problem_specifications()
    assert ps_dir is not None, "Could not locate problem-specifications directory"

    committed_cases_test = cases_test_path.read_text(encoding="utf-8")
    regen_outputs = []

    # 2. Regenerate in two fresh temporary copies
    with tempfile.TemporaryDirectory(prefix="r63_t042_") as tmp:
        tmp_path = Path(tmp)
        # Place problem-specifications next to the track copies
        ps_link = tmp_path / "problem-specifications"
        os.symlink(ps_dir, ps_link)

        copies: list[Path] = []
        for idx in (1, 2):
            track_copy = tmp_path / f"track_copy_{idx}"
            # Copy track including gen package and exercise
            track_copy.mkdir(parents=True, exist_ok=True)
            shutil.copy2(repo_root / "config.json", track_copy / "config.json")
            if (repo_root / "gen").exists():
                shutil.copytree(repo_root / "gen", track_copy / "gen")
            if (repo_root / "gotools").exists():
                shutil.copytree(repo_root / "gotools", track_copy / "gotools")
            ex_copy = track_copy / EXERCISE_REL
            shutil.copytree(ex_dir, ex_copy)
            copies.append(ex_copy)

            # Remove cases_test.go in the copy and regenerate
            (ex_copy / "cases_test.go").unlink()

            env = os.environ.copy()
            env["GO111MODULE"] = "off"
            gen_res = run_cmd(["go", "run", str(ex_copy / ".meta/gen.go")], cwd=track_copy, env=env)
            assert gen_res.returncode == 0, (
                f"Generator failed in copy {idx} (rc={gen_res.returncode}):\n{gen_res.stdout}\n{gen_res.stderr}"
            )
            assert (ex_copy / "cases_test.go").is_file(), f"cases_test.go was not produced in copy {idx}"
            regen_outputs.append((ex_copy / "cases_test.go").read_text(encoding="utf-8"))

        # Compare two generations
        assert normalize_generated_header(regen_outputs[0]) == normalize_generated_header(regen_outputs[1]), (
            "Two temporary copies produced different cases_test.go outputs"
        )
        assert normalize_generated_header(regen_outputs[0]) == normalize_generated_header(committed_cases_test), (
            "Regenerated cases_test.go differs from committed file"
        )

        # 3. Verify learner stub fails
        stub_dir = tmp_path / "stub_test"
        shutil.copytree(ex_dir, stub_dir)
        stub_res = run_cmd(["go", "test", "-count=1", "-json", "./..."], cwd=stub_dir)
        assert stub_res.returncode != 0, "Learner stub unexpectedly passed tests; must remain unsolved!"

        # 4. Verify reference implementation passes
        ref_dir = tmp_path / "ref_test"
        shutil.copytree(ex_dir, ref_dir)
        shutil.copy2(ref_dir / example_files[0], ref_dir / solution_files[0])

        gofmt_res = run_cmd(["gofmt", "-l", solution_files[0], *test_files], cwd=ref_dir)
        assert gofmt_res.returncode == 0, f"gofmt failed: {gofmt_res.stderr}"
        assert not gofmt_res.stdout.strip(), f"Unformatted Go files: {gofmt_res.stdout}"

        ref_res = run_cmd(["go", "test", "-count=1", "-json", "./..."], cwd=ref_dir)
        assert ref_res.returncode == 0, (
            f"Reference test failed (rc={ref_res.returncode}):\n{ref_res.stdout}\n{ref_res.stderr}"
        )

        run_tests, passed, failed = parse_go_test_json(ref_res.stdout)
        # TestVerse has 12 subtests + TestVerse itself + TestSong = at least 13 tests passed
        assert len(passed) >= 13, f"Expected at least 13 passed tests, got {len(passed)}: {passed}"
        assert not failed, f"Reference test failures: {failed}"
        assert "TestSong" in passed, "TestSong did not pass"
        assert "TestVerse" in passed, "TestVerse did not pass"

    return {
        "task": "R63-T042",
        "exercise": str(EXERCISE_REL),
        "two_copy_test_match": True,
        "committed_test_match": True,
        "stub_exit_code": stub_res.returncode,
        "reference_exit_code": ref_res.returncode,
        "executed_tests": run_tests,
        "passed_tests": passed,
        "failed_tests": failed,
        "gofmt_clean": True,
        "anchor_uuids": ANCHOR_UUIDS,
        "copy1_test_content": regen_outputs[0],
        "copy2_test_content": regen_outputs[1],
    }


def main() -> int:
    result = run_verification(ROOT)
    print(
        f"R63-T042 PASS: {len(result['passed_tests'])}/{len(result['executed_tests'])} tests passed against reference "
        f"(stub_rc={result['stub_exit_code']}, two_copy_match={result['two_copy_test_match']})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
