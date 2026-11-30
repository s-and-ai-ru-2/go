# Resistor Color Duo: Reference Implementation Refactor

## Overview

This document describes the scoped readability refactoring of the Go reference implementation for `resistor-color-duo` (`exercises/practice/resistor-color-duo/.meta/example.go`).

## Scope & Invariant

The exercise requires mapping a slice of color names representing resistor color bands to a two-digit integer resistance value.

### Key Invariant
Per the exercise specification:
- Only the first two color bands are significant:
  - Band 0 maps to the **tens** digit.
  - Band 1 maps to the **ones** digit.
- Any additional color bands beyond the first two (such as a 3rd multiplier band or 4th tolerance band) must be ignored.

## Refactor Details

### Before Refactoring
```go
func Value(colors []string) int {
	return 10*colorMap[colors[0]] + colorMap[colors[1]]
}
```
*Critique*: The calculation directly inlined index lookups into an arithmetic expression (`10*colorMap[colors[0]] + colorMap[colors[1]]`). The role of each index and the positional multiplier were implicit.

### After Refactoring
```go
// Value returns the resistance value of a resistor with the given color bands.
// Invariant: resistor-color-duo evaluates only the first two color bands as the
// tens and ones digits (tens*10 + ones); any additional color bands beyond the
// first two are intentionally ignored.
func Value(colors []string) int {
	tens := colorMap[colors[0]]
	ones := colorMap[colors[1]]
	return tens*10 + ones
}
```

### Readability Improvements
1. **Self-Documenting State**: Introduces `tens` and `ones` local variables to explicitly denote the positional significance of `colors[0]` and `colors[1]`.
2. **Explicit Formula**: Writing `tens*10 + ones` clarifies the base-10 digit assembly formula.
3. **Invariant Documentation**: Added a doc comment specifying the exercise invariant regarding trailing band truncation.
4. **Zero Semantic or API Changes**: The function signature `func Value(colors []string) int`, return type, error behavior, and external dependencies remain identical.

## Behavioral Baseline Verification

All 7 canonical cases pass identically before and after the refactoring:
- Brown and black (`[brown, black]` -> 10)
- Blue and grey (`[blue, grey]` -> 68)
- Yellow and violet (`[yellow, violet]` -> 47)
- White and red (`[white, red]` -> 92)
- Orange and orange (`[orange, orange]` -> 33)
- Ignore additional colors (`[green, brown, orange]` -> 51)
- Black and brown, one-digit (`[black, brown]` -> 1)
