import json
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = Path(__file__).resolve().parent
EXERCISE = ROOT / "exercises/practice/piecing-it-together"
CONFIG = json.loads((EXERCISE / ".meta/config.json").read_text())

solution_rel = Path(CONFIG["files"]["solution"][0])
example_rel = Path(CONFIG["files"]["example"][0])
test_files = [EXERCISE / name for name in CONFIG["files"]["test"]]
cases_file = next(path for path in test_files if path.name == "cases_test.go")

expected_test_count = len(
    re.findall(r"description\s*:", cases_file.read_text())
)

def run(command, cwd, output_file):
    result = subprocess.run(
        command, cwd=cwd, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )
    (EVIDENCE / output_file).write_text(result.stdout)
    if result.returncode != 0:
        print(result.stdout)
        raise SystemExit(f"Command failed: {' '.join(command)}")
    return result.stdout

benchmark_source = r'''
package piecingittogether

import "testing"

func scalingCases() []struct {
    name string
    input PuzzleDetails
    want PuzzleDetails
} {
    return []struct {
        name string
        input PuzzleDetails
        want PuzzleDetails
    }{
        {
            name: "Pieces_40",
            input: PuzzleDetails{Pieces: 40, AspectRatio: 1.6},
            want: PuzzleDetails{
                Pieces: 40, Border: 22, Inside: 18,
                Rows: 5, Columns: 8, AspectRatio: 1.6,
                Format: "landscape",
            },
        },
        {
            name: "Pieces_1000",
            input: PuzzleDetails{Pieces: 1000, AspectRatio: 1.6},
            want: PuzzleDetails{
                Pieces: 1000, Border: 126, Inside: 874,
                Rows: 25, Columns: 40, AspectRatio: 1.6,
                Format: "landscape",
            },
        },
        {
            name: "Pieces_9000",
            input: PuzzleDetails{Pieces: 9000, AspectRatio: 1.6},
            want: PuzzleDetails{
                Pieces: 9000, Border: 386, Inside: 8614,
                Rows: 75, Columns: 120, AspectRatio: 1.6,
                Format: "landscape",
            },
        },
    }
}

func TestScalingInputs(t *testing.T) {
    for _, tc := range scalingCases() {
        t.Run(tc.name, func(t *testing.T) {
            got, err := JigsawData(tc.input)
            if err != nil {
                t.Fatalf("JigsawData returned error: %v", err)
            }
            if !Equal(got, tc.want) {
                t.Fatalf("got %#v, want %#v", got, tc.want)
            }
        })
    }
}

func BenchmarkScaling(b *testing.B) {
    for _, tc := range scalingCases() {
        b.Run(tc.name, func(b *testing.B) {
            for b.Loop() {
                _, _ = JigsawData(tc.input)
            }
        })
    }
}
'''

with tempfile.TemporaryDirectory(prefix="R63-T025-") as temp:
    scratch = Path(temp) / "piecing-it-together"

    # copytree includes hidden files such as .meta and .docs
    shutil.copytree(EXERCISE, scratch)

    # Replace only the copied learner solution with the reference.
    shutil.copy2(scratch / example_rel, scratch / solution_rel)

    test_output = run(
        ["go", "test", "-count=1", "-v", "./..."],
        scratch,
        "actual/reference-tests.txt",
    )

    actual_test_count = len(
        re.findall(r"--- PASS: TestJigsawData/", test_output)
    )
    if actual_test_count != expected_test_count:
        raise SystemExit(
            f"Expected {expected_test_count} exercise cases to pass; "
            f"observed {actual_test_count}."
        )

    (scratch / "scaling_benchmark_test.go").write_text(benchmark_source)

    run(
        ["go", "test", "-run", "^TestScalingInputs$", "-count=1"],
        scratch,
        "actual/scaling-correctness.txt",
    )

    benchmark_output = run(
        [
            "go", "test", "-run", "^$",
            "-bench", "^BenchmarkScaling$",
            "-benchtime=100ms", "-count=5",
        ],
        scratch,
        "actual/benchmark-output.txt",
    )

    samples = {"40": [], "1000": [], "9000": []}
    for line in benchmark_output.splitlines():
        match = re.search(
            r"BenchmarkScaling/Pieces_(40|1000|9000)-\d+"
            r"\s+\d+\s+([\d.]+)\s+ns/op",
            line,
        )
        if match:
            samples[match.group(1)].append(float(match.group(2)))

    summary = [
        f"Reference exercise cases passed: {actual_test_count}/{expected_test_count}",
        "Benchmark repetitions requested: 5 per size",
        "Input pattern: Pieces and AspectRatio=1.6; all expected fields asserted first",
    ]

    for size, values in samples.items():
        if len(values) != 5:
            raise SystemExit(
                f"Expected 5 benchmark samples for {size} pieces; got {len(values)}"
            )
        summary.append(
            f"{size} pieces: samples ns/op={values}; "
            f"median={statistics.median(values):.2f} ns/op"
        )

    (EVIDENCE / "actual/summary.txt").write_text("\n".join(summary) + "\n")

    versions = subprocess.run(
        ["go", "version"], text=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, check=True
    ).stdout
    python_version = subprocess.run(
        ["python3", "--version"], text=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, check=True
    ).stdout
    (EVIDENCE / "tool-versions.txt").write_text(
        versions + python_version
    )

    expected = {
        "40": {"pieces": 40, "rows": 5, "columns": 8, "border": 22, "inside": 18},
        "1000": {"pieces": 1000, "rows": 25, "columns": 40, "border": 126, "inside": 874},
        "9000": {"pieces": 9000, "rows": 75, "columns": 120, "border": 386, "inside": 8614},
        "aspect_ratio": 1.6,
        "format": "landscape",
    }
    (EVIDENCE / "expected/scaling-inputs.json").write_text(
        json.dumps(expected, indent=2) + "\n"
    )

    print("\n".join(summary))
    print("\nChecker completed successfully.")
