# Hello World: Test Generation & Maintenance Route

## Purpose

This page documents how `exercises/practice/hello-world/.meta/tests.toml` connects to `exercises/practice/hello-world/hello_world_test.go`, which files are generated versus maintained by hand, and how to verify reproducibility.

## Generator & CI Entry Points

- **Track test generator runner**: `bin/run-generators` iterates over `./exercises/practice/*/.meta/gen.go` and runs `configlet sync --offline --update -e <exercise>` followed by `GO111MODULE=off go run <generator>`.
  - Because `exercises/practice/hello-world/.meta/gen.go` and `cases_test.go` **do not exist**, `bin/run-generators` does not generate Go test code for `hello-world`, and no per-exercise Jinja or Go `text/template` exists.
- **Canonical sync workflow**: `.github/workflows/run-configlet-sync.yml` invokes Exercism's `configlet sync` to synchronize `.meta/tests.toml`, `.docs/instructions.md`, and `.meta/config.json` metadata from `exercism/problem-specifications`.
- **Track test runner**: `bin/run-tests` copies root `*.go` files into a temporary directory, substitutes `.meta/example.go` for `hello_world.go` (or tests the stub directly under `test-stubs`), and runs `go test`.

## Generated vs. Hand-Maintained Files

| Path (relative to `exercises/practice/hello-world/`) | Role | Declared in `.meta/config.json` | Maintained by |
|---|---|---|---|
| `.meta/tests.toml` | Canonical case inclusion registry | — | **Generated / synced** by `configlet sync --tests` |
| `.docs/instructions.md` | Exercise instructions | — | **Generated / synced** by `configlet sync --docs` |
| `.meta/config.json` | File mapping (`solution`, `test`, `example`) & metadata | — | Hand-maintained `files`; metadata synced by `configlet sync --metadata` |
| `hello_world_test.go` | Go unit test (`TestHelloWorld`) & benchmark (`BenchmarkHelloWorld`) | `files.test[0]` | **Hand-maintained** (no `.meta/gen.go`, no `cases_test.go`) |
| `hello_world.go` | Learner stub (`return "Goodbye, Mars!"`) | `files.solution[0]` | **Hand-maintained** (must remain unsolved) |
| `.meta/example.go` | Reference solution (`return "Hello, World!"`) | `files.example[0]` | **Hand-maintained** |
| `go.mod` | Go module (`greeting`, `go 1.27`) | — | **Hand-maintained** |

## Exact Sync / Generation Command

From the repository root (after `./bin/fetch-configlet` and `./bin/configlet info` to prime the local `problem-specifications` cache):

```bash
./bin/configlet sync --offline --update -e hello-world --tests include --docs --metadata -y
```

To verify that no Go test generator exists for `hello-world` (and therefore `hello_world_test.go` is preserved untouched by `bin/run-generators`), check that `exercises/practice/hello-world/.meta/gen.go` is absent.

## Input Files & Case-to-Output Mapping

Inputs:
- `config.json` (repository root track configuration)
- `exercises/practice/hello-world/.meta/config.json`
- `exercises/practice/hello-world/.meta/tests.toml`
- `exercises/practice/hello-world/.meta/example.go`
- `exercises/practice/hello-world/.docs/instructions.md`
- Upstream canonical data: `exercism/problem-specifications` (`exercises/hello-world/canonical-data.json`)

Canonical case mapping:
- Note that `exercises/practice/hello-world/.meta/tests.toml` contains **1** canonical case entry (line 3 of the committed file is the auto-generated header comment `# so comments can be added in a "comment" key.`, not a test case).

| Source | Canonical / Go Identifier | Output in `hello_world_test.go` | Notes |
|---|---|---|---|
| `tests.toml` (`af9ffe10-dc13-42d8-a742-e7bdafac449d`) | `description = "Say Hi!"` (included) | `TestHelloWorld` (`HelloWorld() == "Hello, World!"`) | Hand-maintained in `hello_world_test.go`; expects `"Hello, World!"` |
| Go track convention (not in `tests.toml`) | — | `BenchmarkHelloWorld` (`for b.Loop() { HelloWorld() }`) | Hand-maintained benchmark helper in `hello_world_test.go` |

## Verification

Run either the reusable check or the coursework evidence runner from the repository root:

```bash
python3 tools/course_checks/r63-t032.py
python3 work/R63-T032/check.py
```

The check:
1. Resolves `solution`, `test`, and `example` paths from `exercises/practice/hello-world/.meta/config.json`.
2. Confirms `hello-world` has no `.meta/gen.go` / `cases_test.go` and verifies `.meta/tests.toml` has 1 enabled canonical case (`af9ffe10-dc13-42d8-a742-e7bdafac449d`) mapped to `TestHelloWorld` in `hello_world_test.go`.
3. Runs `configlet sync` independently in two fresh temporary track copies (with `tests.toml` synced from cached `problem-specifications` when `configlet` is available) and asserts that both copies yield identical `hello_world_test.go` and identical parsed `tests.toml` cases (normalizing only generated header/timestamp/commit lines if any).
4. Verifies `hello_world.go` (learner stub) still fails `go test -count=1 ./...` and `.meta/example.go` (copied into `hello_world.go` in a scratch copy) passes `gofmt` and `go test -count=1 ./...` with `TestHelloWorld` executed and passing.
