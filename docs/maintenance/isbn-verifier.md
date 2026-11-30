# Maintenance Notes: isbn-verifier

**Task:** R63-T045 — Measure the scaling of the isbn-verifier reference  
**Student:** Jaidevsingh B Rajpurohit (2601010166)  
**Exercise path:** `exercises/practice/isbn-verifier`

---

## 1. Domain and Input-Size Definition

ISBN-10 is a **fixed-domain** exercise. By specification, every valid or invalid
input reduces (after stripping hyphens) to a string of **at most 13 characters**,
and correctness is determined solely on the 10 significant digits/characters.
There is no "large input" in the conventional algorithmic sense: an input longer
than 13 characters fails at the length gate and is rejected immediately.

| Input size | Meaning | Example |
|---|---|---|
| **N = 10** (standard) | 10-character string without hyphens | `"3598215088"` |
| **N ≤ 13** (hyphenated) | 10 digits + up to 3 hyphens | `"3-598-21508-8"` |
| **N < 10** (short) | Fewer than 10 significant chars | `"359821507"` |

Because the domain is fixed, the analysis below **counts executed operations**
rather than extrapolating a Big-O asymptotic curve.

---

## 2. Operation Count per Phase

The reference implementation (`example.go`) has three phases:

### Phase 1 — `dropHyphen(isbn string) string`

Iterates over every byte of the raw input string to strip `-` characters.

| Input type | Iterations (upper bound) |
|---|---|
| No hyphens (`"3598215088"`) | 10 |
| 3 hyphens (`"3-598-21508-8"`) | 13 |
| Reject-early (too long) | ≤ raw string length |

**Operations per iteration:** one comparison (`char == '-'`), one conditional
string append. At most **13 iterations** for any canonical ISBN-10 input.

### Phase 2 — `strToSlice(isbn string) ([]int, error)`

Iterates over the 10-character stripped string exactly once, performing a
switch/case per character:
- One `unicode.IsLetter` test
- One `char == 'X'` check
- One `strconv.Atoi` for digit characters

**Fixed iterations:** exactly **10** per valid or invalid-length input (early
exit on the first invalid character, so at most 10).

Length guard: `if len(ary) != 10` — O(1) check.

### Phase 3 — `calcCheckDigit(isbn []int) bool`

Loops over all 10 elements exactly once, computing:

```
pool += |idx - 10| * value   (for idx = 0..9)
```

That is **d₁·10 + d₂·9 + d₃·8 + … + d₁₀·1**, followed by one `pool % 11`.

**Fixed iterations:** exactly **10** multiply-add operations + 1 modulo test.

---

## 3. Total Operation Budget (worst-case canonical input)

| Phase | Max iterations | Operations per iter |
|---|---|---|
| `dropHyphen` | 13 | 1 compare + 1 append |
| `strToSlice` | 10 | 2–3 comparisons + possible Atoi |
| `calcCheckDigit` | 10 | 1 multiply + 1 add |
| **Total** | **≤ 33** | — |

**Conclusion:** `IsValidISBN` executes a **fixed upper bound of ≤ 33 iterations**
across all three phases for any input from the canonical test suite. The function
is O(1) in both time and space with respect to any parameter of the ISBN-10
specification.

---

## 4. Measured Timings (median of 5 runs per case, `go test -bench`)

Three representative input sizes from the exercise domain:

| Input | Type | Median ns/op |
|---|---|---|
| `"3-598-21508-8"` (hyphenated, valid) | 13-char raw | see `actual-results.json` |
| `"3598215088"` (no hyphens, valid) | 10-char raw | see `actual-results.json` |
| `"359821507"` (too short, invalid) | 9-char raw | see `actual-results.json` |

> **Note on process-startup vs. algorithm time:** The timing figures in
> `actual-results.json` are captured using Go's `testing.B` microbenchmark,
> which runs the function in a tight loop after warm-up, isolating algorithm
> time from process-startup and compilation overhead. The wall-clock difference
> between the three sizes is negligible and consistent with the fixed O(1)
> characterisation above.

---

## 5. Supported Input Sizes and Limits of Conclusion

- **Canonical domain:** strings of 0–13 raw characters (10 significant + ≤ 3 hyphens).
- **Conclusion holds for:** all inputs that conform to the ISBN-10 specification.
- **Outside this domain:** inputs longer than 13 chars (e.g. ISBN-13) are
  correctly rejected at the length gate; `dropHyphen` would iterate over more
  characters, but that is not a valid input for this exercise.
- **No speedup is claimed** without measurement; the O(1) claim is derived from
  a formal operation count, not from benchmarks alone.

---

## 6. Verification

Run:

```bash
python3 work/R63-T045/check.py
```

Expected output: all canonical test cases pass, learner stub panics, non-zero
test count confirmed, operation-count assertions pass.
