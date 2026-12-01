# Maintenance Runner: `exercises/practice/accumulate`

## Purpose

`tools/course_checks/r63-t039.py` runs the `accumulate` test suite against the maintained reference implementation (`.meta/example.go`) in an isolated temporary directory so that the learner starter file (`exercises/practice/accumulate/accumulate.go`) is never modified.

## Tool Requirements

- **Go** matching `exercises/practice/accumulate/go.mod`
- **`gofmt`** (standard Go toolchain formatter)
- **Python 3** (standard library only; no third-party packages required)

## How It Works

1. Reads `exercises/practice/accumulate/.meta/config.json` to resolve `files.solution` (`accumulate.go`), `files.test` (`accumulate_test.go`), and `files.example` (`.meta/example.go`).
2. Copies the entire `exercises/practice/accumulate/` directory (including dotfiles) into a temporary directory created by `tempfile.TemporaryDirectory`.
3. Substitutes `.meta/example.go` (or an explicit `--solution` file) over `accumulate.go` **only inside the temporary copy**.
4. Executes `go test -v -count=1 ./...` (with optional `-run <regex>`) inside the temporary copy.
5. Parses executed Go test results, reports the executed test count, and exits non-zero if:
   - `go test` returns a non-zero exit code,
   - any test fails, or
   - zero tests were executed (e.g. `testing: warning: no tests to run`).
6. Automatically removes the temporary directory on exit, regardless of success or failure.

## Commands

Run the isolated runner against the maintained reference:

```bash
python3 tools/course_checks/r63-t039.py
```

Run the full coursework verification suite (reference pass, deliberately failing reference, empty test selection, and learner-file SHA-256 integrity checks):

```bash
python3 work/R63-T039/check.py
```
