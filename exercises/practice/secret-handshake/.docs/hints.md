# Hints

## General

- Inspect the lowest five bits of `code` (`uint`) using bitwise AND (`&`) or shifts (`>>`, `<<`):
  - `1` (`0b00001`): `"wink"`
  - `2` (`0b00010`): `"double blink"`
  - `4` (`0b00100`): `"close your eyes"`
  - `8` (`0b01000`): `"jump"`
  - `16` (`0b10000`): reverse the sequence of actions

## Go Representation and Contract Walkthrough

- **Unsigned input (`uint`) and no `error` return:** `Handshake(code uint) []string` takes an unsigned integer, so negative numbers cannot be passed and no error-handling path is part of the contract.
- **Empty slice (`nil` vs `[]string{}`):** `secret_handshake_test.go` checks `len(actual) == 0 && len(tc.expected) == 0`, so returning either `nil` or `[]string{}` is valid when no actions apply (such as `0` or `16`).
- **Ordering and reversal:** Without bit 4 (`code&16 == 0`), actions are ordered from least-significant bit to most-significant bit (`wink` -> `double blink` -> `close your eyes` -> `jump`). With bit 4 set (`code&16 != 0`), that order is reversed.

### Decision Table (Canonical Cases)

| Case Description | Input (`uint`) | Binary (5-bit) | Bit 4 (`16`) Set? | Required Output (`[]string`) |
| :--- | :--- | :--- | :--- | :--- |
| `do nothing for zero` | `0` | `00000` | No | `[]` (`nil` or empty) |
| `wink for 1` | `1` | `00001` | No | `["wink"]` |
| `double blink for 10` | `2` | `00010` | No | `["double blink"]` |
| `close your eyes for 100` | `4` | `00100` | No | `["close your eyes"]` |
| `jump for 1000` | `8` | `01000` | No | `["jump"]` |
| `combine two actions` | `3` | `00011` | No | `["wink", "double blink"]` |
| `all possible actions` | `15` | `01111` | No | `["wink", "double blink", "close your eyes", "jump"]` |
| `reversing no actions still gives no actions` | `16` | `10000` | Yes | `[]` (`nil` or empty) |
| `reverse two actions` | `19` | `10011` | Yes | `["double blink", "wink"]` |
| `reversing one action gives the same action` | `24` | `11000` | Yes | `["jump"]` |
| `reverse all possible actions` | `31` | `11111` | Yes | `["jump", "close your eyes", "double blink", "wink"]` |

### Behavior Outside the Specification

- The specification defines behavior for the rightmost five bits (`0`–`31`). Inputs with bits above bit 4 (`code >= 32`) are left unspecified by the exercise contract and are not tested; do not add extra error returns, panics, or coercion rules for values `>= 32`.
