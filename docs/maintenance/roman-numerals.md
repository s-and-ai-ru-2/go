# Maintenance Guide: `exercises/practice/roman-numerals`

## Isolated Test Runner

`exercises/practice/roman-numerals/roman_numerals.go` is the unsolved learner stub and must remain unmodified in the repository. To test the maintained reference (`.meta/example.go`) safely:

```bash
python3 tools/course_checks/r63-t029.py
```

The runner:
1. Reads `files.solution`, `files.test`, and `files.example` from `exercises/practice/roman-numerals/.meta/config.json`.
2. Records SHA-256 digests of the learner-facing files (`roman_numerals.go`, `roman_numerals_test.go`, `cases_test.go`, `go.mod`).
3. Copies the exercise (including dotfiles) into a temporary directory, substitutes `.meta/example.go` over `roman_numerals.go` only inside that copy, and runs `go test -v -count=1 ./...`.
4. Reports the number of executed test cases and exits non-zero on any non-zero child exit, failed test, or zero-test run.
5. Cleans up the temporary directory in a `finally` block and verifies that all learner-facing file hashes are unchanged.

## Verification Harness

Run the multi-scenario check (real reference, deliberately failing reference, empty test selection, simulated interruption, and unsolved learner stub):

```bash
python3 work/R63-T029/check.py
```

## Tool Requirements

- **Go:** matching `exercises/practice/roman-numerals/go.mod` (`go 1.27`)
- **gofmt:** standard Go formatter
- **Python 3:** standard library (`subprocess`, `tempfile`, `hashlib`, `json`, `re`, `shutil`)
