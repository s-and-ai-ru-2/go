# Strain: mutation-driven regression

## Contract

`Keep` returns elements for which the predicate is true.
`Discard` returns elements for which the predicate is false.
Both operations preserve the relative order of retained elements and do not modify the input.

## Deliberate mutant

The reference implementation's `Discard` condition was deliberately changed from:

    if !fn(entry) {

to:

    if fn(entry) {

This reverses the selection condition. The mutation was applied only to a temporary copy; the maintained reference was not changed.

## Rejecting test

- Description: `discards everything`
- Test UUID: `2f42f9bc-8e06-4afe-a222-051b5d8cd12a`
- Input: `[1, 3, 5]`
- Predicate: always returns true
- Expected result: `[]`
- Mutant result: `[1, 3, 5]`

The original reference passes all 14 generated cases. The mutant fails the named test.

## Verification

Run:

    python3 work/R63-T023/check.py

The check runs the original and mutant in separate temporary exercise copies, checks the number of executed cases, and saves the outputs and tool versions under `work/R63-T023/`.
