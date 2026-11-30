# Hints

## General

- Keep a pointer to both ends of the list. `Push`/`Pop` work at the tail (the end), `Unshift`/`Shift` work at the head (the start).
- Every operation that adds or removes a node has to update up to four pointers: the neighbour's `next`, the other neighbour's `prev`, and possibly the list's head and tail. Most bugs are a forgotten one of these.
- The tests walk the list from `First()` using `Next()` and also check that each node's `Prev()` points back, so a list that only looks right in one direction fails.

## Go representation

- `Node[T comparable]` needs an exported `Value` field; its links can stay unexported and be read through `Next()` and `Prev()`.
- `comparable` is what lets `Delete` use `==` on values of any element type.
- `Pop` and `Shift` return `(T, error)`. When there is nothing to return, return the zero value of `T` (`var zero T`) together with a non-nil error.

## How the generated cases are checked

Each case in `cases_test.go` is a list of operations run against one new list.
`TestList` only compares a result when the case's `expected` is non-zero **or** the operation is `Count`:

- `Pop`/`Shift` with `expected: 0` in the generated file means "result not checked", not "must return 0".
- The `bool` that `Delete` returns is never compared.
- Every `Count` is compared, including `Count() → 0`.

## Decision table: input condition → required result

| Input condition                                       | Required result                                                         | Pinned by                                                                   |
| ----------------------------------------------------- | ----------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| `Push(v)` then `Pop()`                                | `v` comes back (last in, first out at the tail)                         | `pop gets element from the list`                                            |
| `Push(a)`, `Push(b)`, then `Shift()` twice            | `a` then `b` (first in, first out across the ends)                      | `shift gets first element from the list`                                    |
| `Unshift(a)`, `Unshift(b)`, then `Shift()` twice      | `b` then `a`                                                            | `unshift adds element at start of the list`                                 |
| The list was emptied, then a value is added           | `Count()` is 1 and that value is both first and last                    | `popping to empty doesn't break the list`, `shifting to empty doesn't break the list` |
| `Delete(v)` with `v` in the middle                    | `Count()` drops by 1; both neighbours are linked to each other          | `deletes the element with the specified value from the list` (and its re-assigns tail / re-assigns head variants) |
| `Delete(v)` with `v` at the head or the tail          | the head or tail moves to the remaining neighbour                       | `deletes the first of two elements`, `deletes the second of two elements`   |
| `Delete(v)` with `v` the only element                 | the list is empty: `Count()` is 0                                       | `deletes the only element`                                                  |
| `Delete(v)` with `v` not in the list                  | nothing changes                                                         | `delete does not modify the list if the element is not found`               |
| `Delete(v)` with `v` present more than once           | exactly one node is removed, searching from the head                    | `deletes only the first occurrence`                                         |

### Not specified by the tests

Neither the generated cases nor the track's extra tests pin these down, so the tests accept any reasonable choice:

- The value and error from `Pop`/`Shift` on an **empty** list. Returning the zero value and a non-nil error matches the signature, but no test calls them on an empty list or checks a specific error value.
- What `Delete` returns, including for a value that is not in the list.
- `Delete` on an empty list.

Do not add extra rules (such as panicking on an empty `Pop`, or keeping the values sorted) that the tests do not ask for.

## Walkthrough of selected cases

The operations column shows each case exactly as `cases_test.go` runs it; `→ not checked` marks a result the test ignores.

| Case                                                                          | Operations and checked results                                                                                                   |
| ----------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| pop, push, shift, and unshift can be used in any order                        | `Push(1), Push(2), Pop() → 2, Push(3), Shift() → 1, Unshift(4), Push(5), Shift() → 4, Pop() → 5, Shift() → 3`                    |
| count is correct after mutation                                               | `Push(31), Count() → 1, Unshift(43), Count() → 2, Shift() → not checked, Count() → 1, Pop() → not checked, Count() → 0`          |
| popping to empty doesn't break the list                                       | `Push(41), Push(59), Pop() → not checked, Pop() → not checked, Push(47), Count() → 1, Pop() → 47`                                |
| shifting to empty doesn't break the list                                      | `Push(41), Push(59), Shift() → not checked, Shift() → not checked, Push(47), Count() → 1, Shift() → 47`                          |
| deletes the element with the specified value from the list, re-assigns tail   | `Push(71), Push(83), Push(79), Delete(83), Count() → 2, Pop() → 79, Pop() → 71`                                                  |
| deletes the element with the specified value from the list, re-assigns head   | `Push(71), Push(83), Push(79), Delete(83), Count() → 2, Shift() → 71, Shift() → 79`                                              |
| delete does not modify the list if the element is not found                   | `Push(89), Delete(103), Count() → 1`                                                                                             |
| deletes only the first occurrence                                             | `Push(73), Push(9), Push(9), Push(107), Delete(9), Count() → 3, Pop() → 107, Pop() → 9, Pop() → 73`                              |

Why these outcomes follow from the specification:

- **Any order:** after `Push(1), Push(2)` the list is `1 2`; `Pop` takes the tail (`2`). `Push(3)` gives `1 3`; `Shift` takes the head (`1`). `Unshift(4), Push(5)` gives `4 3 5`, so `Shift → 4`, `Pop → 5`, `Shift → 3`.
- **Count after mutation:** the count follows every change, including the two removals whose values are not checked; ending at `Count() → 0` proves both ends were really removed.
- **Popping / shifting to empty:** the removed values are not checked. What matters is that once the list is empty, head and tail are both cleared, so the next `Push(47)` becomes both ends and is returned by either `Pop` or `Shift`.
- **Re-assigns tail / head:** `83` is in the middle, so neither end pointer changes. Popping twice from the tail (or shifting twice from the head) walks across the gap, so those `Prev` (or `Next`) links must skip the deleted node.
- **Not found:** deleting a missing value leaves the single node in place, so `Count() → 1`.
- **First occurrence:** after `Delete(9)` exactly one `9` remains (`Count() → 3`) and the order is `73 9 107`. Both `9`s have the same value, so this case cannot tell which one was removed; "first" means the search starts at the head, but only the count and the order are actually checked.
