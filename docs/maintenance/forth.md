# Forth: Reference Complexity & Scaling Study

## Overview

This document analyzes the time and memory scaling of `Forth(input []string) ([]int, error)` in `exercises/practice/forth/.meta/example.go`.

## Cost Model

For a program consisting of $N$ flat Forth tokens (integer literals, built-in arithmetic operators `+`, `-`, `*`, `/`, and stack operations `DUP`, `DROP`, `SWAP`, `OVER`, or non-nested user-defined words):

1. **Tokenization and parsing (`parse`)**: `strings.FieldsFunc` splits each phrase in $O(\text{bytes})$, and each token is translated once into an `operatorTyp` entry. Integer literals allocate a small closure capturing the parsed `int`. Total parse time and `opList` space are $O(N)$.
2. **Execution (`Forth`)**: Each `operatorTyp.fn(&stack)` performs $O(1)$ amortized slice operations (`pop`, `pop2`, `push` on `stack` initialized with capacity 8). Total execution time is $O(N)$, and peak stack space is $O(N)$ in the worst case (bounded by stack height).
3. **Eager user-definition expansion**: User-defined words (`: name ... ;`) are stored in `userDefs[name]` as expanded `[]operatorTyp` slices and copied by value (`append(oplist, udef...)`) on each invocation.

## Separating Compilation and Startup from Algorithm Work

To isolate algorithm execution from Go compilation and process startup:
- Test binary compilation (`go test -c -o forth_bench.test .`) took **0.2922 s** once.
- Bare process startup (`forth_bench.test -test.run=^$`, executing zero tests) took **0.3772 s**.
- Algorithm timings below were measured inside the already-compiled benchmark binary using `-test.bench=^BenchmarkScalingN -test.benchmem -test.benchtime=50ms -test.count=7`.

## Measured Input Sizes and Results

Environment: `go version go1.27.4 darwin/arm64`, `Python 3.14.7`.

Input definition: valid single-phrase Forth programs of $N \in \{100, 1{,}000, 10{,}000\}$ whitespace-separated tokens constructed as `((N - 4) / 4)` repetitions of `"1 2 + drop"` followed by `"1 2 + dup"`. Before timing, `TestScalingCorrectness` asserts that all three sizes return `[]int{3, 3}` with `err == nil`.

| Input Size ($N$ tokens) | Repetitions | Median Time (`ns/op`) | Min – Max (`ns/op`) | Median Cost / Token (`ns/token`) | Median Memory (`B/op`) | Median Allocs (`allocs/op`) |
|---|---|---|---|---|---|---|
| 100 | 7 | 6,412.0 | 6,282.0 – 6,959.0 | 64.12 | 10,416.0 | 88 |
| 1,000 | 7 | 58,826.0 | 58,309.0 – 59,507.0 | 58.83 | 111,064.0 | 770 |
| 10,000 | 7 | 669,056.0 | 657,201.0 – 678,099.0 | 66.91 | 1,614,189.0 | 7,534 |

Across two orders of magnitude ($100 \to 10{,}000$ tokens, $100\times$ input growth), median algorithm runtime scales by **$104.3\times$** (`6.41 µs` to `669.06 µs`, roughly `59–67 ns/token`), and allocations scale linearly (`88` to `7,534 allocs/op`), consistent with $O(N)$ time and $O(N)$ space. Note that even for $N = 10{,}000$, algorithm work (`0.67 ms`) is more than $500\times$ smaller than one-time binary startup (`377.2 ms`) and compilation (`292.2 ms`).

## Limits of the Conclusion

1. **Nested multiplying user definitions (`: w_k w_{k-1} w_{k-1} ;`)**: Because `parse` eagerly copies `userDefs[w]` slices at parse time rather than dispatching through indirect word calls, a chain of $D$ definitions each invoking the previous word $b > 1$ times expands to $\Theta(b^D)$ `operatorTyp` entries and $\Theta(b^D)$ runtime (`TestScalingCorrectness` checks $D = 4$ producing $2^4 = 16$ stack entries). Linear $O(N)$ scaling holds only when expanded operator count $M$ is $O(N)$.
2. **Literal allocation pattern**: Half of the tokens in the benchmarked workload are integer literals (`1`, `2`), each allocating an `operatorTyp` closure; workloads dominated by built-in operators allocate fewer closures per token, while large-stack workloads incur slice growth reallocations.
3. **Environment scope**: Single-machine measurements on `darwin/arm64` reflect Go 1.27 allocator behavior and CPU frequency; absolute timings should not be compared across machines without re-running `python3 work/R63-T035/check.py`.

## Verification

Run from the repository root:

```bash
python3 work/R63-T035/check.py
```

This verifies the learner stub fails (`rc=1`), passes all 54 enabled canonical cases against `.meta/example.go`, asserts correctness on all scaling inputs before benchmarking, and records 7 benchmark repetitions per size under `work/R63-T035/`.
