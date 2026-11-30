# Maintenance Guide: `exercises/practice/go-counting`

## File-Role Map (`.meta/config.json`)

The `files` object in `exercises/practice/go-counting/.meta/config.json` declares the maintained files for this exercise:

| Role | Declared Path(s) | Purpose | Maintenance Type |
| --- | --- | --- | --- |
| `solution` | `go_counting.go` | Learner stub (`NewGame`, `Territory`, `Territories`, `AllTerritories`); must stay unsolved in the repo | Hand-maintained |
| `test` | `go_counting_test.go` | Test runner (`TestTerritory`, `TestTerritories`) and benchmarks | Hand-maintained |
| `test` | `cases_test.go` | Test case data (`oneTerritoryTestCases`, `allTerritoriesTestCases`) | **Generated** by `.meta/gen.go` |
| `example` | `.meta/example.go` | Reference solution used by CI and verification harnesses | Hand-maintained |

### Supporting Metadata & Generator Files

- `exercises/practice/go-counting/go.mod` — Hand-maintained Go module file (`module gocounting`, `go 1.27`).
- `exercises/practice/go-counting/.meta/gen.go` — Hand-maintained generator template that reads canonical data from `exercism/problem-specifications` and emits `cases_test.go`.
- `exercises/practice/go-counting/.meta/tests.toml` — **Generated/synced** via `configlet sync` (`description`, `reimplements`, inclusion flags).
- `exercises/practice/go-counting/.docs/instructions.md` — **Generated/synced** from `problem-specifications` via `configlet sync`.

## How the Runner Finds `cases_test.go` and `.meta/example.go`

1. **`cases_test.go`:** Both `go_counting_test.go` and `cases_test.go` belong to `package gocounting` and end in `_test.go`. When `go test -count=1 ./...` runs in `exercises/practice/go-counting`, the Go toolchain automatically compiles all `*_test.go` files in the directory together, so `TestTerritory` and `TestTerritories` directly reference `oneTerritoryTestCases` and `allTerritoriesTestCases` from `cases_test.go`.
2. **`.meta/example.go`:** The Go toolchain ignores dot-directories such as `.meta/` during normal `go test`. Instead, verification runners read `files.example` (`".meta/example.go"`) and `files.solution` (`"go_counting.go"`) from `.meta/config.json`, copy the exercise into a temporary directory, overwrite `go_counting.go` with `.meta/example.go` only inside that temporary copy, and run `go test -count=1 ./...`.

## Reproducible Validation

Validate that all paths in `.meta/config.json` resolve inside `exercises/practice/go-counting` without parent traversal (`..`) and exist on disk:

```bash
python3 tools/course_checks/r63-t028.py
```

Run the full isolated test & invalid-fixture verification:

```bash
python3 work/R63-T028/check.py
```
