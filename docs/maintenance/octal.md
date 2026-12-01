# Maintenance Map: `exercises/practice/octal`

## File-Role Map

All maintained paths are declared in `exercises/practice/octal/.meta/config.json` under the `files` object and resolve inside `exercises/practice/octal/`:

| Role | Declared Path | Purpose |
| :--- | :--- | :--- |
| `solution` (learner stub) | `exercises/practice/octal/octal.go` | Unsolved starter stub distributed to learners; must remain unmodified. |
| `test` | `exercises/practice/octal/octal_test.go` | Go test suite (`TestParseOctal`, 5 cases in `testCases`, plus `BenchmarkParseOctal`). |
| `example` (reference) | `exercises/practice/octal/.meta/example.go` | Maintained reference implementation of `ParseOctal`. |
| `editor` | *(not declared in `config.json`)* | Optional role; no extra editor files are configured for `octal`. |
| Module manifest | `exercises/practice/octal/go.mod` | Go module definition (`module octal`) used by `go test`. |
| Instructions | `exercises/practice/octal/.docs/instructions.md` | Exercise problem statement for learners. |

## How the Runner Resolves Test and Reference Files

1. The runner reads `exercises/practice/octal/.meta/config.json` and parses the `files` object directly (no heuristic filename search).
2. Each declared relative path (`files.solution`, `files.test`, `files.example`, and optional `files.editor`) is joined to `exercises/practice/octal/`, resolved, and checked to ensure:
   - It is not an absolute path and contains no `..` parent traversal.
   - Its resolved path stays inside `exercises/practice/octal/`.
   - The target file exists on disk.
3. To test the reference without modifying the learner stub, the runner copies `exercises/practice/octal/` (including dotfiles) to a temporary directory, copies `.meta/example.go` over `octal.go` inside that temporary copy, and runs `go test -v -count=1 ./...` there.

## Generated vs. Maintained Artifacts

- **Maintained hand-authored files:** `octal.go`, `octal_test.go`, `.meta/example.go`, `.meta/config.json`, `.docs/instructions.md`, and `go.mod`.
- **Generated / absent in `octal`:** Unlike newer exercises that use `configlet` / `gen.go` to generate `cases_test.go` from `.meta/tests.toml`, `octal` stores its 5 test cases directly in `octal_test.go` and has no generated `cases_test.go` or `.meta/tests.toml`.
- **Coursework evidence (not for upstream):** `work/R63-T038/` holds temporary verification outputs and is excluded from any upstream PR.

## Reproducible Validation Command

```bash
python3 tools/course_checks/r63-t038.py
python3 work/R63-T038/check.py
```
