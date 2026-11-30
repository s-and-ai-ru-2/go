# Running `exercises/practice/diamond` against its reference

`tools/course_checks/r63-t049.py` runs the diamond tests against the maintained reference solution without touching the learner files.
Use it when you change `.meta/example.go`, regenerate `cases_test.go`, or want to confirm the exercise still works on a new Go release.

## Requirements

- Go matching the `go` directive in `exercises/practice/diamond/go.mod` (currently `go 1.27`), with `gofmt` (it ships with Go).
- Python 3.11 or newer (standard library only).
- Optional, for regenerating tests: [configlet][configlet], fetched with `bin/fetch-configlet`.

## Command

From the repository root:

```bash
python3 tools/course_checks/r63-t049.py
```

Expected output (the temporary path differs on every run):

```text
TEMPDIR /tmp/r63-t049-diamond-XXXXXXXX
PASS: ok; 17 case(s) ran (17 passed, 0 failed, 0 skipped)
```

The 17 cases are the 5 generated cases in `cases_test.go` (subtests of `TestDiamond`) and 12 property-based tests in `diamond_test.go` that use `testing/quick` with random letters.

Options:

| Option                | Effect                                                                                   |
| --------------------- | ---------------------------------------------------------------------------------------- |
| `--reference PATH`    | Test another reference file instead of `files.example[0]`.                               |
| `--run REGEX`         | Passed to `go test -run`; a selection that matches nothing is reported as a failure.     |
| `--json`              | Also print the full report (counts, per-test results, learner hashes) as JSON.           |
| `--local-toolchain`   | Use the installed Go even if it is older than `go.mod`; lowers the directive in the temporary copy only. |

## What it does

1. Reads `files.solution`, `files.test` and `files.example` from `.meta/config.json` and rejects any path that leaves the exercise directory.
2. Hashes the learner files (`diamond.go`, `diamond_test.go`, `cases_test.go`) with SHA-256.
3. Copies the whole exercise, dotfiles included, into a new temporary directory. The copy has its own `go.mod`, so it is a scratch module.
4. Copies the reference over `diamond.go` **in the copy only** and runs `go test -count=1 -json ./...` there. `-count=1` disables the test cache.
5. Counts the leaf test cases from the JSON events, deletes the temporary directory, and hashes the learner files again. The cleanup runs in a `finally` block, so it also happens on failure, on Ctrl-C (SIGINT) and on SIGTERM.

## Exit status

| Code    | Meaning                                                                  |
| ------- | ------------------------------------------------------------------------ |
| `0`     | `go test` passed and at least one case ran.                              |
| `1`     | `go test` exited non-zero, a case failed, or zero cases ran.             |
| `2`     | Configuration error: bad `config.json` path or missing reference file.   |
| `3`     | Learner files changed during the run (indicates a bug in the runner).    |
| `130`   | Interrupted; the temporary copy has been removed.                        |

## Verifying the runner itself

`python3 work/R63-T049/check.py` exercises the runner against the real reference, a deliberately failing reference, an empty test selection (`--run '^$'`), and runs interrupted with SIGINT and SIGTERM.
For each one it checks the exit status, that the temporary directory is gone, and that the learner file hashes are unchanged.
Its evidence (inputs, expected and actual results, tool versions) is written to `work/R63-T049/`.

[configlet]: https://exercism.org/docs/building/configlet
