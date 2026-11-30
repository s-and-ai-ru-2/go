# Reverse String: Mutation-Driven Regression Analysis

## Overview

This page documents a deliberate mutation of the Go reference implementation for `reverse-string` (`exercises/practice/reverse-string/.meta/example.go`) and the existing canonical test case that rejects it.

## Canonical Scope

`exercises/practice/reverse-string/.meta/tests.toml` defines **9** canonical entries:
- **7 included**:
  - `c3b7d806-dced-49ee-8543-933fd1719b1c` (`an empty string`)
  - `01ebf55b-bebb-414e-9dec-06f7bb0bee3c` (`a word`)
  - `0f7c07e4-efd1-4aaa-a07a-90b49ce0b746` (`a capitalized word`)
  - `71854b9c-f200-4469-9f5c-1e8e5eff5614` (`a sentence with punctuation`)
  - `1f8ed2f3-56f3-459b-8f3e-6d8d654a1f6c` (`a palindrome`)
  - `b9e7dec1-c6df-40bd-9fa3-cd7ded010c4c` (`an even-sized word`)
  - `1bed0f8a-13b0-4bd3-9d59-3d0593326fa2` (`wide characters`)
- **2 excluded**:
  - `93d7e1b8-f60f-4f3c-9559-4056e10d2ead` (`grapheme cluster with pre-combined form`)
  - `1028b2c1-6763-4459-8540-2da47ca512d9` (`grapheme clusters`)

All 7 enabled cases appear in `exercises/practice/reverse-string/cases_test.go` and pass against the unmodified reference implementation.

## Documented Mutant

- **Location**: `Reverse(s string) string` in `exercises/practice/reverse-string/.meta/example.go`
- **Original code**:
  ```go
  runes := []rune(s)
  for i, j := 0, len(runes)-1; i < j; i, j = i+1, j-1 {
      runes[i], runes[j] = runes[j], runes[i]
  }
  return string(runes)
  ```
- **Mutated code** (swaps raw bytes instead of Unicode runes):
  ```go
  runes := []byte(s)
  for i, j := 0, len(runes)-1; i < j; i, j = i+1, j-1 {
      runes[i], runes[j] = runes[j], runes[i]
  }
  return string(runes)
  ```

### Underlying Assumption Exposed

In Go, a `string` is a read-only sequence of arbitrary bytes, customarily interpreted as UTF-8 encoded text. Converting a string to `[]byte` assumes that each character occupies exactly one byte. This assumption holds for ASCII characters (0–127), which is why the mutant passes all 6 ASCII canonical test cases (`an empty string`, `a word`, `a capitalized word`, `a sentence with punctuation`, `a palindrome`, and `an even-sized word`).

However, Unicode characters outside ASCII require between 2 and 4 bytes in UTF-8. Reversing bytes breaks multi-byte code points by reversing the byte order of the encoding itself, resulting in invalid UTF-8 sequences. To correctly preserve characters, strings must be decoded into Unicode code points (`[]rune`) before reversal.

## Rejecting Test Cases & Minimal Diagnostic Inputs

| Canonical UUID | Go Test Name | Input | Expected | Mutant Output | Status |
|---|---|---|---|---|---|
| `1bed0f8a-13b0-4bd3-9d59-3d0593326fa2` | `TestReverse/wide_characters` | `"子猫"` | `"猫子"` | `\xab\x8c\xe7\x90\xad\xe5` (corrupted) | **REJECTED** |
| (track-specific) | `TestReverseMultibyte/a_multi-byte_test_case` | `"Hello, 世界"` | `"界世 ,olleH"` | Corrupted `"世界"` bytes | **REJECTED** |

### Smallest Rejecting Input
- **In existing test suite**: `"子猫"` (2 runes, 6 bytes in UTF-8).
- **Smallest allowed by specification**: A single 2-byte rune such as `"é"` (`U+00E9`, UTF-8 bytes `\xc3\xa9`). Byte reversal produces `\xa9\xc3`, which is invalid UTF-8.

## Verification

Run from the repository root:

```bash
python3 work/R63-T043/check.py
```

This validates in isolated temporary directories:
1. Learner stub (`reverse_string.go`) fails tests (`rc=1`, unsolved).
2. Unmodified reference (`.meta/example.go`) passes all tests (`rc=0`, 7/7 canonical cases and all track tests pass).
3. Mutated reference (`[]byte` mutant) fails `TestReverse/wide_characters` while passing all 6 ASCII cases.
4. Go source formatting (`gofmt -l`) is clean.
5. All verification evidence is recorded in `work/R63-T043/`.
