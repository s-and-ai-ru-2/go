# Piecing It Together reference scaling

## Scope

This report measures the maintained reference implementation in
`exercises/practice/piecing-it-together/.meta/example.go`. The learner solution
was left unchanged. The checker reads solution and example paths from
`.meta/config.json`, copies the exercise (including hidden files) into a
temporary directory, substitutes the reference only in that copy, and runs
the exercise tests there.

## Correctness checks

- All 7 enabled exercise cases passed against the reference.
- Three additional scaling inputs were checked against their complete expected
  `PuzzleDetails` values before benchmarking.
- Each scaling input supplied only `Pieces` and `AspectRatio`; the reference
  inferred the remaining fields.

## Scaling inputs and measurements

All inputs are valid landscape puzzles with aspect ratio 1.6.

| Pieces | Rows | Columns | Border | Inside | Median ns/op |
|---:|---:|---:|---:|---:|---:|
| 40 | 5 | 8 | 22 | 18 | 29.08 |
| 1,000 | 25 | 40 | 126 | 874 | 69.65 |
| 9,000 | 75 | 120 | 386 | 8,614 | 158.70 |

Five benchmark samples were collected for each size using Go's benchmark
runner with `-benchtime=100ms -count=5`.

| Pieces | Five samples (ns/op) |
|---:|---|
| 40 | 35.99, 29.00, 29.05, 29.08, 29.15 |
| 1,000 | 70.31, 69.83, 69.65, 69.44, 69.46 |
| 9,000 | 163.10, 159.90, 158.50, 158.70, 158.40 |

The reported median is calculated from those five samples. These are
in-process benchmark timings for `JigsawData`, not the elapsed time for
starting Go, compiling the package, or running the test command.

## Complexity analysis

`JigsawData` tracks seven fields. Each successful refinement pass establishes
at least one previously unknown field, so no more than seven successful passes
are needed. A pass that makes no progress returns an insufficient-data error.

Most helper functions perform a fixed number of arithmetic operations and
comparisons. The variable-length scans are:

- `setDetailsForSquare`: at most `Inside` iterations.
- `setDetailsFromAspect`: at most `Pieces` iterations.
- `setRowsColumnsFromBorder`: at most `Pieces` iterations.

The scans can stop earlier when a matching layout is found. With at most
seven refinement passes, the worst-case time bound is O(Pieces + Inside).
The implementation uses O(1) auxiliary space.

## Limits of the measurements

The benchmark inputs exercise the landscape aspect-ratio path. They do not
measure the square-specific inside scan, nor do three input sizes establish
performance for every possible puzzle shape. The timings are machine- and
runtime-dependent and include benchmark-loop overhead. They should not be
interpreted as a universal speed guarantee or as proof of exact linear
scaling. The complexity bound comes from inspecting the loop limits and
refinement-pass invariant, not from fitting a curve to these measurements.
