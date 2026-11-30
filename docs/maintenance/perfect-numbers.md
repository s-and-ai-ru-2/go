# Perfect Numbers: Canonical Case Rationale

## Reference Architecture

The Go reference implementation (`exercises/practice/perfect-numbers/.meta/example.go`) defines:
- A custom type `Classification string` with constants:
  - `ClassificationDeficient Classification = "deficient"`
  - `ClassificationPerfect   Classification = "perfect"`
  - `ClassificationAbundant  Classification = "abundant"`
- An error sentinel `var ErrOnlyPositive = errors.New("positive number is required")`
- A single classification function:
  ```go
  func Classify(n int64) (Classification, error)
  ```

### Classification Algorithm
1. Rejection: If `n <= 0`, return `("", ErrOnlyPositive)`.
2. Factor Summation: Accumulate proper divisors `i` where `1 <= i < n` and `n % i == 0`.
3. Early Exit / Bounds: If at any point the running sum exceeds `n`, the loop can terminate early or classify as `ClassificationAbundant`.
4. Result Matching:
   - If `sum == n`: `ClassificationPerfect`
   - If `sum < n`: `ClassificationDeficient`
   - If `sum > n`: `ClassificationAbundant`

All calculations occur with standard signed 64-bit integers (`int64`), accommodating large inputs within standard numeric bounds.

## Canonical Case Coverage

`exercises/practice/perfect-numbers/.meta/tests.toml` contains **14** canonical case entries: **14 included** and **0 excluded** (unchanged before and after this review).

| UUID | Canonical Description | Go Test Name | Status | Rationale & Go Behavior |
|---|---|---|---|---|
| `163e8e86-7bfd-4ee2-bd68-d083dc3381a3` | `Smallest perfect number is classified correctly` | `TestClassifiesCorrectly/Smallest_perfect_number_is_classified_correctly` | Included | `Classify(6)` checks proper divisors `1, 2, 3`. Their sum equals `6` (`sum == n`), returning `(ClassificationPerfect, nil)`. |
| `169a7854-0431-4ae0-9815-c3b6d967436d` | `Medium perfect number is classified correctly` | `TestClassifiesCorrectly/Medium_perfect_number_is_classified_correctly` | Included | `Classify(28)` checks proper divisors `1, 2, 4, 7, 14`. Their sum equals `28` (`sum == n`), returning `(ClassificationPerfect, nil)`. |
| `ee3627c4-7b36-4245-ba7c-8727d585f402` | `Large perfect number is classified correctly` | `TestClassifiesCorrectly/Large_perfect_number_is_classified_correctly` | Included | `Classify(33550336)` loops `i` from `1` to `n-1` accumulating proper divisors in `int64` without overflow within signed 64-bit bounds, matching `sum == n` and returning `(ClassificationPerfect, nil)`. |

### Inclusion Counts
- **Total canonical cases:** 14
- **Before review:** 14 included, 0 excluded
- **After review:** 14 included, 0 excluded
- **Learner stub:** Remains untouched and unsolved (`panic("Please implement the Classify function")`).

## Verification

Run the automated check from the repository root:

```bash
python3 work/R63-T041/check.py
```

This validates:
1. `tests.toml` parses correctly and includes non-empty `comment` rationales for the target UUIDs citing Go operations.
2. Learner stub fails tests (`returncode != 0`).
3. Reference implementation passes all 14 canonical test cases plus track-specific tests (`returncode == 0`, 0 failures).
4. Code passes `gofmt`.
5. Inputs, tool versions, expected results, and actual results are saved to `work/R63-T041/`.
