# Circular Buffer: Canonical Case Rationale

## Reference Architecture

The Go reference implementation (`exercises/practice/circular-buffer/.meta/example.go`) models `Buffer` using Go's standard library `container/ring` with the "one slot open" technique (`NewBuffer(size)` allocates `ring.New(size + 1)` and sets `start = end`). Its public API implements `io.ByteReader` (`ReadByte() (byte, error)`) and `io.ByteWriter` (`WriteByte(c byte) error`), alongside `Overwrite(c byte)` and `Reset()`.

The test generator (`exercises/practice/circular-buffer/.meta/gen.go`) maps canonical integer items (`0..9`) to ASCII bytes (`byte(o.Item + '0')`) and canonical operations (`read`, `write`, `overwrite`, `clear`) to `ReadByte`, `WriteByte`, `Overwrite`, and `Reset`.

## Canonical Case Coverage

`exercises/practice/circular-buffer/.meta/tests.toml` contains **14** canonical case entries: **14 included** and **0 excluded** (unchanged before and after this review).

| UUID | Canonical Description | Go Test Name | Status | Rationale & Go Behavior |
|---|---|---|---|---|
| `28268ed4-4ff3-45f3-820e-895b44d53dfa` | `reading empty buffer should fail` | `TestRun/reading_empty_buffer_should_fail` | Included | `NewBuffer(1)` creates a `ring.New(2)` with `b.start == b.end`. `ReadByte()` checks `b.start == b.end` and returns `(0, errors.New("buffer empty"))`, verifying Go `(byte, error)` error-return semantics rather than exceptions or sentinel bytes. |
| `2e6db04a-58a1-425d-ade8-ac30b5f318f3` | `can read an item just written` | `TestRun/can_read_an_item_just_written` | Included | `WriteByte('1')` verifies `b.end.Next() != b.start` (guaranteed for `capacity = 1` by the `size + 1 = 2` ring), assigns `b.end.Value = '1'`, and advances `b.end`. `ReadByte()` then type-asserts `b.start.Value.(byte)` and advances `b.start`, verifying the `io.ByteWriter` to `io.ByteReader` round-trip. |
| `90741fe8-a448-45ce-be2b-de009a24c144` | `each item may only be read once` | `TestRun/each_item_may_only_be_read_once` | Included | After `WriteByte('1')`, the first `ReadByte()` returns `'1', nil` and advances `b.start = b.start.Next()`, restoring `b.start == b.end`. The second `ReadByte()` hits `b.start == b.end` and returns an error, verifying destructive read semantics. |

## Verification

Run the automated check from the repository root:

```bash
python3 work/R63-T031/check.py
```

This validates TOML parsing, verifies inclusion counts (`14` included, `0` excluded), confirms all enabled descriptions exist in `cases_test.go`, verifies the learner stub fails, and executes `go test -count=1 ./...` against `.meta/example.go` in an isolated temporary copy.
