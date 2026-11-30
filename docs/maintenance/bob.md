# Bob: Mutation-Driven Regression Analysis

## Overview

This page documents a deliberate single-condition mutation of `exercises/practice/bob/.meta/example.go` and the existing canonical test cases that reject it.

## Canonical Scope

`exercises/practice/bob/.meta/tests.toml` defines **27** canonical entries: **26 included** and **1 excluded** (`66953780-165b-4e7e-8ce3-4bcb80b6385a`, reimplemented by `2c7278ac-f955-4eb4-bf8f-e33eb4116a15`). All 26 enabled cases appear in `exercises/practice/bob/cases_test.go` and pass against the unmodified reference implementation.

## Documented Mutant

- **Location**: `yelling(remark string) bool` in `exercises/practice/bob/.meta/example.go`
- **Original condition**:
  ```go
  return strings.ToUpper(remark) == remark && strings.ToLower(remark) != strings.ToUpper(remark)
  ```
- **Mutated condition** (removes the "must contain at least one cased letter" guard):
  ```go
  return strings.ToUpper(remark) == remark
  ```

### Underlying Assumption Exposed

Removing `strings.ToLower(remark) != strings.ToUpper(remark)` models the common mistake of assuming that invariance under `strings.ToUpper` implies shouting. For strings composed solely of digits, whitespace, or punctuation, `strings.ToUpper(remark) == remark` evaluates to `true` even though the remark contains no letters.

## Rejecting Test Cases & Minimal Diagnostic Inputs

| Canonical UUID | Go Test Name | Input | Expected | Mutant Output |
|---|---|---|---|---|
| `bb0011c5-cd52-4a5b-8bfb-a87b6283b0e2` | `TestHey/question_with_no_letters` | `"4?"` | `"Sure."` | `"Calm down, I know what I'm doing!"` |
| `9bfc677d-ea3a-45f2-be44-35bc8fa3753e` | `TestHey/non-letters_with_question` | `":) ?"` | `"Sure."` | `"Calm down, I know what I'm doing!"` |
| `f7bc4b92-bdff-421e-a238-ae97f230ccac` | `TestHey/no_letters` | `"1, 2, 3"` | `"Whatever."` | `"Whoa, chill out!"` |

- **Smallest rejecting inputs allowed by the specification**:
  - Question without letters: `"?"` (1 byte; in the existing suite, `"4?"` at 2 bytes in `bb0011c5-cd52-4a5b-8bfb-a87b6283b0e2`).
  - Statement without letters: `"1"` (1 byte; reduced from `"1, 2, 3"` in `f7bc4b92-bdff-421e-a238-ae97f230ccac`).

## Verification

Run from the repository root:

```bash
python3 work/R63-T033/check.py
```

This runs `go test -count=1 ./...` in isolated temporary copies against:
1. The unmodified learner stub (`bob.go`) — expected to fail.
2. The unmodified reference (`.meta/example.go`) — expected to pass all 26 enabled cases.
3. The mutated reference — expected to fail specifically on the 3 non-letter cases listed above while passing the remaining 23 cases.
