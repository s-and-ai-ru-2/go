# Hints

## Ordinal Suffix Decision Table

The exercise asks you to format a customer's position using an ordinal numeral. The rule from `instructions.md` has exactly **two layers**:

1. **Teens override (the "11/12/13 exception"):** When the last two digits of `number` are 11, 12, or 13, always use `"th"` — no matter what the last single digit is.
2. **Last-digit rule (applied only when the teens override does NOT fire):** End in 1 → `"st"`, end in 2 → `"nd"`, end in 3 → `"rd"`, anything else → `"th"`.

The key insight is that the tens digit is checked **first** (is `number % 100 / 10 == 1`?). If it is, the last digit is ignored entirely.

### Decision Table (all test cases)

| `number` | Last 2 digits (`% 100`) | Tens digit (`% 100 / 10`) | Last digit (`% 10`) | Suffix | Rule that fires |
| --- | --- | --- | --- | --- | --- |
| 1 | 01 | 0 | 1 | `st` | last-digit 1 |
| 2 | 02 | 0 | 2 | `nd` | last-digit 2 |
| 3 | 03 | 0 | 3 | `rd` | last-digit 3 |
| 4 | 04 | 0 | 4 | `th` | default |
| 5 | 05 | 0 | 5 | `th` | default |
| 6 | 06 | 0 | 6 | `th` | default |
| 7 | 07 | 0 | 7 | `th` | default |
| 8 | 08 | 0 | 8 | `th` | default |
| 9 | 09 | 0 | 9 | `th` | default |
| 10 | 10 | 1 | 0 | `th` | tens override (last two = 10, tens = 1) |
| 11 | 11 | 1 | 1 | `th` | teens override (last two = 11) |
| 12 | 12 | 1 | 2 | `th` | teens override (last two = 12) |
| 13 | 13 | 1 | 3 | `th` | teens override (last two = 13) |
| 21 | 21 | 2 | 1 | `st` | last-digit 1 (tens = 2, not 1) |
| 22 | 22 | 2 | 2 | `nd` | last-digit 2 (22 is a multiple of 11, but tens = 2 ≠ 1) |
| 33 | 33 | 3 | 3 | `rd` | last-digit 3 (33 is a multiple of 11, but tens = 3 ≠ 1) |
| 52 | 52 | 5 | 2 | `nd` | last-digit 2 (52 is a multiple of 13, but tens = 5 ≠ 1) |
| 62 | 62 | 6 | 2 | `nd` | last-digit 2 |
| 72 | 72 | 7 | 2 | `nd` | last-digit 2 (72 is a multiple of 12, but tens = 7 ≠ 1) |
| 91 | 91 | 9 | 1 | `st` | last-digit 1 (91 is a multiple of 13, but tens = 9 ≠ 1) |
| 100 | 00 | 0 | 0 | `th` | default |
| 101 | 01 | 0 | 1 | `st` | last-digit 1 |
| 112 | 12 | 1 | 2 | `th` | teens override (last two = 12) |
| 123 | 23 | 2 | 3 | `rd` | last-digit 3 (tens = 2 ≠ 1) |
| 972 | 72 | 7 | 2 | `nd` | last-digit 2 (72 is a multiple of 12, but tens = 7 ≠ 1) |

### Why Multiples of 11, 12, and 13 Are Not Special

The instructions mention multiples of 11/12/13 only in test-case **descriptions** to clarify a common misconception: `22`, `33`, `52`, `72`, `91`, `972` are multiples of 11, 11, 13, 12, 13, 12 respectively, but their tens digits are not 1, so the teens override does **not** fire and the last-digit rule applies normally. The ordinal suffix depends solely on the last two digits (`% 100`) — not on any factor of the number.

### Output Sentence Format

The sentence is exactly:

```
<name>, you are the <number><suffix> customer we serve today. Thank you!
```

There is no space between `<number>` and `<suffix>`.

### Numbers Outside the Contract (1–999)

The instructions state "Yaʻqūb expects to use numbers from 1 up to 999." Behaviour for `0`, negative numbers, or values ≥ 1000 is **not specified** by the exercise. Your implementation is not required to handle or reject them; the test suite does not exercise those inputs.
