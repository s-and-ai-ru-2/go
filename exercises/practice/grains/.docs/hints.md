# Hints

## General

- Square `n` holds `2` to the power of `n - 1` grains, so square 64 holds `2^63`.
- `2^63` fits in a `uint64` but not in an `int64`, which is why both functions return `uint64`.
- The whole board holds `2^64 - 1` grains: one less than a value that `uint64` cannot represent.
- Squares outside `1..64` must return a non-nil `error`; the value returned alongside it is not checked.

## Choosing an approach

There are two quite different ways to represent the board.

**Compute each square on demand.**
The board is never stored: the square number _is_ the exponent.
A left shift of `1` by `n - 1` places is exactly `2^(n-1)`, and the total has a closed form.
This is what the reference solution does.
It costs no memory and constant time per call.

**Materialise the board.**
Build a `[64]uint64` once by starting at `1` and doubling into the next cell, then index it for a square and add up its cells for the total.
This mirrors the story in the instructions (each square is double the one before) and needs no knowledge of exponents or bit operations, which can make it easier to read and to check by hand.

The trade-off: the table costs 64 × 8 = 512 bytes for the life of the program, plus 63 multiplications to fill it and 64 additions for every `Total()` call, while shifting is a single instruction.
For this exercise both are fast; prefer shifting when you want the cheapest answer and the table when you want the code to read like the problem statement.

Whichever you choose, watch the edges:

- Shifting with a too-large count is not an error in Go: `1 << 64` on a `uint64` is `0`, so validate the input first.
- Writing the total as `1<<64 - 1` only works as an untyped constant expression; computing `1 << 64` at run time in a `uint64` overflows to `0`.
- Indexing a 64-element array with square `65` (index 64) panics, so the range check is not optional there either.

### Worked example

Square 3, both ways:

| Approach   | Steps                                   | Result |
| ---------- | --------------------------------------- | ------ |
| Shift      | `3 - 1 = 2`, `1 << 2` = `0b100`         | 4      |
| Board      | cells `[1, 2, 4, …]`, index `3 - 1 = 2` | 4      |

Square 1 gives `1` either way (a shift by `0`, or the first cell), and square 64 gives `9223372036854775808` (`2^63`, the top bit of a `uint64`).
Square 0 and square 65 are both outside `1..64` and must produce an error before any shifting or indexing happens.
