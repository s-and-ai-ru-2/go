#!/usr/bin/env python3
"""Automated correctness and scaling check for R63-T035 (forth)."""
from __future__ import annotations

import json
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXERCISE_REL = Path("exercises/practice/forth")
EXERCISE_DIR = ROOT / EXERCISE_REL
EVIDENCE_DIR = ROOT / "work/R63-T035"

SCALING_SIZES = [100, 1000, 10000]
REPETITIONS = 7

SCALING_TEST_GO = """package forth

import (
	"slices"
	"strings"
	"testing"
)

func buildFlatForthProgram(tokenCount int) string {
	// Each block "1 2 + drop" has 4 tokens and leaves stack height unchanged.
	// Final block "1 2 + dup" has 4 tokens and leaves []int{3, 3}.
	if tokenCount < 4 || tokenCount%4 != 0 {
		panic("tokenCount must be a multiple of 4 >= 4")
	}
	repeats := (tokenCount - 4) / 4
	var b strings.Builder
	b.Grow(tokenCount * 3)
	for range repeats {
		b.WriteString("1 2 + drop ")
	}
	b.WriteString("1 2 + dup")
	return b.String()
}

func TestScalingCorrectness(t *testing.T) {
	want := []int{3, 3}
	for _, size := range []int{100, 1000, 10000} {
		prog := buildFlatForthProgram(size)
		if gotTokens := len(strings.Fields(prog)); gotTokens != size {
			t.Fatalf("token count = %d, want %d", gotTokens, size)
		}
		got, err := Forth([]string{prog})
		if err != nil {
			t.Fatalf("Forth(size=%d) returned error: %v", size, err)
		}
		if !slices.Equal(got, want) {
			t.Fatalf("Forth(size=%d) = %v, want %v", size, got, want)
		}
	}

	// Verify the eager-inlining exponential bound on D=4 chained doubling words:
	// w1 pushes 2 ones; w4 pushes 2^4 = 16 ones.
	chain := []string{
		": w1 1 dup ;",
		": w2 w1 w1 ;",
		": w3 w2 w2 ;",
		": w4 w3 w3 ;",
		"w4",
	}
	gotChain, err := Forth(chain)
	if err != nil {
		t.Fatalf("Forth(chain) returned error: %v", err)
	}
	if len(gotChain) != 16 {
		t.Fatalf("Forth(chain) len = %d, want 16", len(gotChain))
	}
}

func BenchmarkScalingN100(b *testing.B) {
	prog := []string{buildFlatForthProgram(100)}
	b.ResetTimer()
	for b.Loop() {
		res, err := Forth(prog)
		if err != nil || len(res) != 2 {
			b.Fatalf("unexpected result: %v, %v", res, err)
		}
	}
}

func BenchmarkScalingN1000(b *testing.B) {
	prog := []string{buildFlatForthProgram(1000)}
	b.ResetTimer()
	for b.Loop() {
		res, err := Forth(prog)
		if err != nil || len(res) != 2 {
			b.Fatalf("unexpected result: %v, %v", res, err)
		}
	}
}

func BenchmarkScalingN10000(b *testing.B) {
	prog := []string{buildFlatForthProgram(10000)}
	b.ResetTimer()
	for b.Loop() {
		res, err := Forth(prog)
		if err != nil || len(res) != 2 {
			b.Fatalf("unexpected result: %v, %v", res, err)
		}
	}
}
"""


def run_cmd(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, check=False)


def parse_go_test_json(stdout: str) -> tuple[list[str], list[str], list[str]]:
    run_subtests: list[str] = []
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
        if action == "run" and "/" in test_name:
            run_subtests.append(test_name)
        elif action == "pass" and "/" in test_name:
            passed.append(test_name)
        elif action == "fail" and "/" in test_name:
            failed.append(test_name)
    return run_subtests, passed, failed


def parse_benchmarks(stdout: str) -> dict[int, list[dict[str, float]]]:
    pattern = re.compile(
        r"^BenchmarkScalingN(\d+)-\d+\s+(\d+)\s+([0-9.]+)\s+ns/op\s+([0-9.]+)\s+B/op\s+(\d+)\s+allocs/op$"
    )
    results: dict[int, list[dict[str, float]]] = {s: [] for s in SCALING_SIZES}
    for line in stdout.splitlines():
        m = pattern.match(line.strip())
        if m:
            size = int(m.group(1))
            results[size].append(
                {
                    "iterations": int(m.group(2)),
                    "ns_per_op": float(m.group(3)),
                    "bytes_per_op": float(m.group(4)),
                    "allocs_per_op": int(m.group(5)),
                }
            )
    return results


def main() -> int:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    inputs_dir = EVIDENCE_DIR / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)

    config_path = EXERCISE_DIR / ".meta/config.json"
    tests_toml_path = EXERCISE_DIR / ".meta/tests.toml"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    solution_rel = config["files"]["solution"][0]
    test_files = config["files"]["test"]
    example_rel = config["files"]["example"][0]

    shutil.copy2(config_path, inputs_dir / "config.json")
    shutil.copy2(tests_toml_path, inputs_dir / "tests.toml")
    shutil.copy2(EXERCISE_DIR / example_rel, inputs_dir / "example.go")

    toml_data = tomllib.loads(tests_toml_path.read_text(encoding="utf-8"))
    enabled_count = sum(
        1 for entry in toml_data.values() if isinstance(entry, dict) and entry.get("include", True) is not False
    )
    assert enabled_count == 54, f"Expected 54 enabled canonical cases, got {enabled_count}"

    with tempfile.TemporaryDirectory(prefix="r63_t035_") as tmp:
        tmp_path = Path(tmp)

        # 1. Stub must remain unsolved
        stub_dir = tmp_path / "stub"
        shutil.copytree(EXERCISE_DIR, stub_dir)
        stub_res = run_cmd(["go", "test", "-count=1", "-json", "./..."], cwd=stub_dir)
        assert stub_res.returncode != 0, "Learner stub unexpectedly passed tests!"

        # 2. Reference canonical suite (54 cases)
        ref_dir = tmp_path / "ref"
        shutil.copytree(EXERCISE_DIR, ref_dir)
        shutil.copy2(ref_dir / example_rel, ref_dir / solution_rel)

        gofmt_res = run_cmd(["gofmt", "-l", solution_rel, *test_files], cwd=ref_dir)
        assert gofmt_res.returncode == 0 and not gofmt_res.stdout.strip(), (
            f"gofmt failed: {gofmt_res.stdout}{gofmt_res.stderr}"
        )

        ref_res = run_cmd(["go", "test", "-count=1", "-json", "./..."], cwd=ref_dir)
        assert ref_res.returncode == 0, f"Reference tests failed:\n{ref_res.stdout}\n{ref_res.stderr}"
        ref_run, ref_passed, ref_failed = parse_go_test_json(ref_res.stdout)
        assert len(ref_run) == 54, f"Expected 54 executed cases, got {len(ref_run)}"
        assert len(ref_passed) == 54 and not ref_failed, f"Reference failures: {ref_failed}"

        # 3. Correctness assertions on all scaling inputs BEFORE timing
        scale_dir = tmp_path / "scaling"
        shutil.copytree(ref_dir, scale_dir)
        (scale_dir / "scaling_test.go").write_text(SCALING_TEST_GO, encoding="utf-8")

        t0 = time.perf_counter()
        corr_res = run_cmd(["go", "test", "-count=1", "-v", "-run", "TestScalingCorrectness", "./..."], cwd=scale_dir)
        compile_plus_test_s = time.perf_counter() - t0
        assert corr_res.returncode == 0, f"Scaling correctness test failed:\n{corr_res.stdout}\n{corr_res.stderr}"

        # Precompile test binary once so process startup / compile time is separated from benchmark iterations
        bench_bin = scale_dir / "forth_bench.test"
        build_t0 = time.perf_counter()
        build_res = run_cmd(["go", "test", "-c", "-o", str(bench_bin), "."], cwd=scale_dir)
        compile_seconds = time.perf_counter() - build_t0
        assert build_res.returncode == 0, f"Failed to compile benchmark binary: {build_res.stderr}"

        # Measure bare process startup overhead using -test.run=^$ (runs 0 tests)
        startup_t0 = time.perf_counter()
        noop_res = run_cmd([str(bench_bin), "-test.run=^$"], cwd=scale_dir)
        startup_seconds = time.perf_counter() - startup_t0
        assert noop_res.returncode == 0, f"No-op binary run failed: {noop_res.stderr}"

        # Run benchmark 7 repetitions per size
        bench_res = run_cmd(
            [
                str(bench_bin),
                "-test.run=^$",
                "-test.bench=^BenchmarkScalingN",
                "-test.benchmem",
                "-test.benchtime=50ms",
                f"-test.count={REPETITIONS}",
            ],
            cwd=scale_dir,
        )
        assert bench_res.returncode == 0, f"Benchmark failed:\n{bench_res.stdout}\n{bench_res.stderr}"

    parsed = parse_benchmarks(bench_res.stdout)
    summary_by_size = {}
    for size in SCALING_SIZES:
        samples = parsed[size]
        assert len(samples) == REPETITIONS, f"Expected {REPETITIONS} repetitions for size={size}, got {len(samples)}"
        ns_vals = [s["ns_per_op"] for s in samples]
        b_vals = [s["bytes_per_op"] for s in samples]
        alloc_vals = [s["allocs_per_op"] for s in samples]
        med_ns = statistics.median(ns_vals)
        med_b = statistics.median(b_vals)
        med_alloc = statistics.median(alloc_vals)
        summary_by_size[str(size)] = {
            "tokens": size,
            "repetitions": REPETITIONS,
            "samples": samples,
            "median_ns_per_op": round(med_ns, 2),
            "min_ns_per_op": round(min(ns_vals), 2),
            "max_ns_per_op": round(max(ns_vals), 2),
            "median_ns_per_token": round(med_ns / size, 2),
            "median_bytes_per_op": round(med_b, 2),
            "median_allocs_per_op": med_alloc,
        }

    # Sanity check monotonic scaling with 10x input growth
    assert summary_by_size["1000"]["median_ns_per_op"] > summary_by_size["100"]["median_ns_per_op"]
    assert summary_by_size["10000"]["median_ns_per_op"] > summary_by_size["1000"]["median_ns_per_op"]

    go_ver = run_cmd(["go", "version"], cwd=ROOT).stdout.strip()
    py_ver = run_cmd([sys.executable, "--version"], cwd=ROOT).stdout.strip()
    git_ver = run_cmd(["git", "--version"], cwd=ROOT).stdout.strip()
    (EVIDENCE_DIR / "tool-versions.txt").write_text(
        f"{go_ver}\n{py_ver}\n{git_ver}\n", encoding="utf-8"
    )
    (EVIDENCE_DIR / "benchmark-raw.txt").write_text(bench_res.stdout, encoding="utf-8")

    expected_results = {
        "task": "R63-T035",
        "exercise": str(EXERCISE_REL),
        "expected_stub_exit_nonzero": True,
        "expected_reference_exit_code": 0,
        "expected_executed_cases": 54,
        "scaling_token_sizes": SCALING_SIZES,
        "repetitions_per_size": REPETITIONS,
        "expected_complexity_flat_tokens": "O(N) time and O(N) space",
        "expected_scaling_output": [3, 3],
    }
    actual_results = {
        "task": "R63-T035",
        "stub_exit_code": stub_res.returncode,
        "reference_exit_code": ref_res.returncode,
        "reference_executed_count": len(ref_run),
        "reference_passed_count": len(ref_passed),
        "correctness_before_timing_passed": corr_res.returncode == 0,
        "compile_plus_correctness_wall_seconds": round(compile_plus_test_s, 4),
        "compile_only_seconds": round(compile_seconds, 4),
        "binary_startup_only_seconds": round(startup_seconds, 4),
        "scaling_summary": summary_by_size,
        "gofmt_clean": True,
    }
    (EVIDENCE_DIR / "expected-results.json").write_text(
        json.dumps(expected_results, indent=2) + "\n", encoding="utf-8"
    )
    (EVIDENCE_DIR / "actual-results.json").write_text(
        json.dumps(actual_results, indent=2) + "\n", encoding="utf-8"
    )

    print(
        "R63-T035 PASS: "
        f"ref={len(ref_passed)}/{len(ref_run)}, stub_rc={stub_res.returncode}, "
        + ", ".join(
            f"N={s}: median={summary_by_size[str(s)]['median_ns_per_op']} ns/op"
            for s in SCALING_SIZES
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
