# Twelve Days: Test Generation & Maintenance Route

## Purpose

This document explains the test generation and maintenance route for `exercises/practice/twelve-days`, connecting canonical data from `exercism/problem-specifications` and `exercises/practice/twelve-days/.meta/tests.toml` to `exercises/practice/twelve-days/cases_test.go` and `twelve_days_test.go`.

## Generator & CI Entry Points

- **Track generator runner**: `bin/run-generators` iterates through all `./exercises/practice/*/.meta/gen.go` scripts. For `twelve-days`, it executes:
  1. `configlet sync --offline --update -e twelve-days` (or with `--tests include --docs --metadata -y`)
  2. `GO111MODULE=off go run ./exercises/practice/twelve-days/.meta/gen.go`
- **Track test runner**: `bin/run-tests` copies the exercise into a scratch directory, swaps `.meta/example.go` in place of `twelve_days.go`, and executes `go test -count=1 ./...`.
- **Sync workflow**: `.github/workflows/run-configlet-sync.yml` checks out `problem-specifications` and keeps `.meta/tests.toml`, `.docs/instructions.md`, and `.meta/config.json` synchronized.

## Generated vs. Hand-Maintained Files

| Path (relative to `exercises/practice/twelve-days/`) | Role | Declared in `.meta/config.json` | Maintained by |
|---|---|---|---|
| `.meta/tests.toml` | Canonical case registry & tracking | — | **Generated / synced** by `configlet sync --tests` |
| `.docs/instructions.md` | Exercise instructions | — | **Generated / synced** by `configlet sync --docs` |
| `.meta/config.json` | Exercise metadata & file registry | — | Hand-maintained file lists; metadata synced by `configlet sync --metadata` |
| `.meta/gen.go` | Go test code generator script | — | **Hand-maintained** track generator |
| `cases_test.go` | Generated test cases (`testCases` slice and `song` slice) | `files.test[1]` | **Generated** by `.meta/gen.go` via Go's `text/template` |
| `go.mod` | Exercise module definition (`module twelvedays`, `go 1.27`) | — | **Generated / updated** by `gen.Gen()` |
| `twelve_days_test.go` | Hand-maintained test harness (`TestVerse`, `TestSong`, `BenchmarkVerse`, `BenchmarkSong`) | `files.test[0]` | **Hand-maintained** |
| `twelve_days.go` | Learner stub with function signatures (`Verse`, `Song`) | `files.solution[0]` | **Hand-maintained** (must remain unsolved) |
| `.meta/example.go` | Reference solution implementing `Verse` and `Song` | `files.example[0]` | **Hand-maintained** |

## Exact Generation Command

From the repository root (ensuring `problem-specifications` is available in `../problem-specifications` or cached via `./bin/configlet info`):

```bash
./bin/configlet sync --offline --update -e twelve-days --tests include --docs --metadata -y
GO111MODULE=off go run ./exercises/practice/twelve-days/.meta/gen.go
```

The generator reads canonical data from `exercises/twelve-days/canonical-data.json`, checks exclusions in `.meta/tests.toml`, applies the `tmpl` template in `.meta/gen.go`, formats the code using `go/format` (`gofmt`), and writes `cases_test.go` and `go.mod`.

## Input Files & Case-to-Output Mapping

### Input Files
- Upstream canonical data: `exercises/twelve-days/canonical-data.json` in `problem-specifications`
- Track configuration: `exercises/practice/twelve-days/.meta/config.json`
- Inclusions registry: `exercises/practice/twelve-days/.meta/tests.toml`
- Test generator: `exercises/practice/twelve-days/.meta/gen.go`

### Canonical Case Mapping

`exercises/practice/twelve-days/.meta/tests.toml` registers 15 canonical test cases from `problem-specifications` for the `recite` property:
- **12 single-verse cases** (`startVerse == endVerse`, 1 through 12):
  Filtered into `var testCases = []testCase{...}` by `.meta/gen.go` (`{{ if eq .Input.StartVerse .Input.EndVerse }}`).
  Executed by `TestVerse(t *testing.T)` in `twelve_days_test.go`.
- **3 range cases** (`startVerse != endVerse` or multi-verse recite):
  1. `da8b9013-b1e8-49df-b6ef-ddec0219e398` (`recites first three verses of the song`, `startVerse: 1, endVerse: 3`):
     Not rendered as a separate function because the Go API exposes `Verse(int) string` and `Song() string` instead of a general `Recite(start, end)`. The individual verses are tested by `TestVerse`.
  2. `c095af0d-3137-4653-ad32-bfb899eda24c` (`recites three verses from the middle of the song`, `startVerse: 4, endVerse: 6`):
     Likewise not rendered directly; individual verses are verified via `TestVerse`.
  3. `20921bc9-cc52-4627-80b3-198cbbfcf9b7` (`recites the whole song`, `startVerse: 1, endVerse: 12`):
     Specifically captured by `.meta/gen.go` (`{{if eq .Input.StartVerse 1}}{{ if eq .Input.EndVerse 12 }}`) to populate `var song = []string{...}`.
     Executed by `TestSong(t *testing.T)` in `twelve_days_test.go` comparing `Song()` against `strings.Join(song, "\n")`.

| UUID | Canonical Description | Range (`startVerse` - `endVerse`) | Target in Go Test Files | Handling in `.meta/gen.go` & Tests |
|---|---|---|---|---|
| `c0b5a5e6-c89d-49b1-a6b2-9f523bff33f7` | `first day a partridge in a pear tree` | 1 - 1 | `testCases[0]` / `TestVerse` | Rendered into `testCases`; runs in `TestVerse` subtest. |
| `1c64508a-df3d-420a-b8e1-fe408847854a` | `second day two turtle doves` | 2 - 2 | `testCases[1]` / `TestVerse` | Rendered into `testCases`; runs in `TestVerse` subtest. |
| `a919e09c-75b2-4e64-bb23-de4a692060a8` | `third day three french hens` | 3 - 3 | `testCases[2]` / `TestVerse` | Rendered into `testCases`; runs in `TestVerse` subtest. |
| `9bed8631-ec60-4894-a3bb-4f0ec9fbe68d` | `fourth day four calling birds` | 4 - 4 | `testCases[3]` / `TestVerse` | Rendered into `testCases`; runs in `TestVerse` subtest. |
| `cf1024f0-73b6-4545-be57-e9cea565289a` | `fifth day five gold rings` | 5 - 5 | `testCases[4]` / `TestVerse` | Rendered into `testCases`; runs in `TestVerse` subtest. |
| `50bd3393-868a-4f24-a618-68df3d02ff04` | `sixth day six geese-a-laying` | 6 - 6 | `testCases[5]` / `TestVerse` | Rendered into `testCases`; runs in `TestVerse` subtest. |
| `8f29638c-9bf1-4680-94be-e8b84e4ade83` | `seventh day seven swans-a-swimming` | 7 - 7 | `testCases[6]` / `TestVerse` | Rendered into `testCases`; runs in `TestVerse` subtest. |
| `7038d6e1-e377-47ad-8c37-10670a05bc05` | `eighth day eight maids-a-milking` | 8 - 8 | `testCases[7]` / `TestVerse` | Rendered into `testCases`; runs in `TestVerse` subtest. |
| `37a800a6-7a56-4352-8d72-0f51eb37cfe8` | `ninth day nine ladies dancing` | 9 - 9 | `testCases[8]` / `TestVerse` | Rendered into `testCases`; runs in `TestVerse` subtest. |
| `10b158aa-49ff-4b2d-afc3-13af9133510d` | `tenth day ten lords-a-leaping` | 10 - 10 | `testCases[9]` / `TestVerse` | Rendered into `testCases`; runs in `TestVerse` subtest. |
| `08d7d453-f2ba-478d-8df0-d39ea6a4f457` | `eleventh day eleven pipers piping` | 11 - 11 | `testCases[10]` / `TestVerse` | Rendered into `testCases`; runs in `TestVerse` subtest. |
| `0620fea7-1704-4e48-b557-c05bf43967f0` | `twelfth day twelve drummers drumming` | 12 - 12 | `testCases[11]` / `TestVerse` | Rendered into `testCases`; runs in `TestVerse` subtest. |
| `da8b9013-b1e8-49df-b6ef-ddec0219e398` | `recites first three verses of the song` | 1 - 3 | Covered by `Verse(1..3)` | Multi-verse slice omitted by `gen.go` template; verses covered by `TestVerse`. |
| `c095af0d-3137-4653-ad32-bfb899eda24c` | `recites three verses from the middle of the song` | 4 - 6 | Covered by `Verse(4..6)` | Multi-verse slice omitted by `gen.go` template; verses covered by `TestVerse`. |
| `20921bc9-cc52-4627-80b3-198cbbfcf9b7` | `recites the whole song` | 1 - 12 | `var song` / `TestSong` | Captured by `gen.go` template to construct `var song = []string{...}`; tested in `TestSong`. |

## Verification

Run the automated checks from the repository root:

```bash
python3 tools/course_checks/r63-t042.py
python3 work/R63-T042/check.py
```

The check verifies:
1. Two independent temporary generations produce identical `cases_test.go` after normalizing the header commit line (`// Commit:`).
2. The learner stub fails with a non-zero exit code (`unsolved`).
3. The reference solution (`.meta/example.go`) passes all 12 `TestVerse` cases and `TestSong` (13 tests total) with exit code 0.
4. Go source formatting (`gofmt -l`) is clean across all files.
5. Evidence artifacts are saved in `work/R63-T042/`.
