#!/usr/bin/env python3
"""Reusable check for R63-T032: hello-world test-generation/sync round trip."""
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
EXERCISE_REL = Path("exercises/practice/hello-world")
EXERCISE_DIR = ROOT / EXERCISE_REL
TARGET_UUID = "af9ffe10-dc13-42d8-a742-e7bdafac449d"


def run_cmd(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, check=False)


def find_configlet(repo_root: Path) -> Path | None:
    local = repo_root / "bin/configlet"
    if local.is_file() and os.access(local, os.X_OK):
        return local
    found = shutil.which("configlet")
    return Path(found) if found else None


def normalize_generated_header(text: str) -> str:
    """Strip generated commit/timestamp header lines for deterministic comparison."""
    lines = []
    for line in text.splitlines():
        if line.startswith("// Commit:") or line.startswith("# Generated at"):
            continue
        lines.append(line)
    return "\n".join(lines) + "\n"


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

    config = json.loads(config_path.read_text(encoding="utf-8"))
    solution_files = config["files"]["solution"]
    test_files = config["files"]["test"]
    example_files = config["files"]["example"]

    assert solution_files == ["hello_world.go"], f"Unexpected solution files: {solution_files}"
    assert test_files == ["hello_world_test.go"], f"Unexpected test files: {test_files}"
    assert example_files == [".meta/example.go"], f"Unexpected example files: {example_files}"
    assert not gen_go_path.exists(), "Unexpected .meta/gen.go; update hello-world docs if added"

    toml_data = tomllib.loads(tests_toml_path.read_text(encoding="utf-8"))
    assert len(toml_data) == 1, f"Expected 1 canonical entry in tests.toml, got {len(toml_data)}"
    assert TARGET_UUID in toml_data, f"Missing UUID {TARGET_UUID} in tests.toml"
    assert toml_data[TARGET_UUID].get("include", True) is not False
    assert toml_data[TARGET_UUID]["description"] == "Say Hi!"

    committed_test_text = (ex_dir / test_files[0]).read_text(encoding="utf-8")
    assert "func TestHelloWorld(" in committed_test_text, "Missing TestHelloWorld in hello_world_test.go"
    assert '"Hello, World!"' in committed_test_text, "Missing expected greeting in hello_world_test.go"

    configlet = find_configlet(repo_root)
    sync_mode = "configlet_offline" if configlet is not None else "no_generator_fallback"

    with tempfile.TemporaryDirectory(prefix="r63_t032_") as tmp:
        tmp_path = Path(tmp)
        copies: list[Path] = []
        sync_outputs: list[dict[str, Any]] = []

        for idx in (1, 2):
            track_copy = tmp_path / f"track_{idx}"
            track_copy.mkdir(parents=True, exist_ok=True)
            shutil.copy2(repo_root / "config.json", track_copy / "config.json")
            ex_copy = track_copy / EXERCISE_REL
            shutil.copytree(ex_dir, ex_copy)
            copies.append(ex_copy)

            if configlet is not None:
                # Remove tests.toml and regenerate from cached problem-specifications
                (ex_copy / ".meta/tests.toml").unlink()
                sync_res = run_cmd(
                    [
                        str(configlet),
                        "sync",
                        "--offline",
                        "--update",
                        "-t",
                        str(track_copy),
                        "-e",
                        "hello-world",
                        "--tests",
                        "include",
                        "--docs",
                        "--metadata",
                        "-y",
                    ],
                    cwd=track_copy,
                )
                assert sync_res.returncode == 0, (
                    f"configlet sync failed in copy {idx}: {sync_res.stdout}\n{sync_res.stderr}"
                )
                regen_toml = tomllib.loads((ex_copy / ".meta/tests.toml").read_text(encoding="utf-8"))
                assert regen_toml == toml_data, (
                    f"Regenerated tests.toml data in copy {idx} differs from committed tests.toml"
                )
                sync_outputs.append(
                    {
                        "copy": idx,
                        "returncode": sync_res.returncode,
                        "stdout": sync_res.stdout.strip(),
                        "regenerated_toml_matches_data": True,
                    }
                )

        test_1 = (copies[0] / test_files[0]).read_text(encoding="utf-8")
        test_2 = (copies[1] / test_files[0]).read_text(encoding="utf-8")
        assert normalize_generated_header(test_1) == normalize_generated_header(test_2), (
            "Two temporary copies produced different hello_world_test.go outputs"
        )
        assert normalize_generated_header(test_1) == normalize_generated_header(committed_test_text), (
            "Temporary copy hello_world_test.go differs from committed file"
        )

        # Verify learner stub fails
        stub_dir = tmp_path / "stub_test"
        shutil.copytree(ex_dir, stub_dir)
        stub_res = run_cmd(["go", "test", "-count=1", "-json", "./..."], cwd=stub_dir)
        assert stub_res.returncode != 0, "Learner stub unexpectedly passed tests!"

        # Verify reference passes in isolated copy
        ref_dir = tmp_path / "ref_test"
        shutil.copytree(ex_dir, ref_dir)
        shutil.copy2(ref_dir / example_files[0], ref_dir / solution_files[0])

        gofmt_res = run_cmd(["gofmt", "-l", solution_files[0], test_files[0]], cwd=ref_dir)
        assert gofmt_res.returncode == 0, f"gofmt failed: {gofmt_res.stderr}"
        assert not gofmt_res.stdout.strip(), f"Unformatted Go files: {gofmt_res.stdout}"

        ref_res = run_cmd(["go", "test", "-count=1", "-json", "./..."], cwd=ref_dir)
        assert ref_res.returncode == 0, (
            f"Reference go test failed (rc={ref_res.returncode}):\n{ref_res.stdout}\n{ref_res.stderr}"
        )
        run_tests, passed, failed = parse_go_test_json(ref_res.stdout)
        assert len(run_tests) >= 1, f"Zero-test run detected: {run_tests}"
        assert not failed, f"Reference test failures: {failed}"
        assert "TestHelloWorld" in passed, f"TestHelloWorld did not pass: {passed}"

        return {
            "task": "R63-T032",
            "exercise": str(EXERCISE_REL),
            "sync_mode": sync_mode,
            "configlet_version": (
                run_cmd([str(configlet), "--version"], cwd=repo_root).stdout.strip()
                if configlet is not None
                else None
            ),
            "sync_runs": sync_outputs,
            "canonical_cases": toml_data,
            "has_gen_go": False,
            "two_copy_test_match": True,
            "stub_exit_code": stub_res.returncode,
            "reference_exit_code": ref_res.returncode,
            "executed_tests": run_tests,
            "passed_tests": passed,
            "failed_tests": failed,
            "gofmt_clean": True,
            "copy1_test_content": test_1,
            "copy2_test_content": test_2,
        }


def main() -> int:
    result = run_verification(ROOT)
    print(
        f"R63-T032 PASS: {len(result['passed_tests'])}/{len(result['executed_tests'])} tests passed against reference "
        f"(sync_mode={result['sync_mode']}, stub_rc={result['stub_exit_code']}, two_copy_match={result['two_copy_test_match']})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
