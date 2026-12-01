# Hints

## General

- If `name` is empty (`""`), fall back to `"you"` before building the greeting.
- Keep the exact punctuation and spacing: `One for <name>, one for me.`

## Approach Selection: String Concatenation vs. `strings.Builder`

In Go, strings are immutable byte slices, so there are two common ways to assemble the output:

1. **Direct `+` concatenation (reference representation):**
   - Combine `"One for "`, the resolved recipient (`name` or `"you"`), and `", one for me."` with `+`.
   - The Go compiler lowers a fixed 3-part concatenation into a single runtime allocation (`concatstring3`), so there are no intermediate string copies.
   - **Trade-off:** Best for a small, fixed number of segments because it is concise and allocates once without extra struct setup.

2. **`strings.Builder` buffer (alternative representation):**
   - Use a `switch` on `name` to select `"you"` or `name`, pre-size a `strings.Builder` with `Grow`, and append each segment with `WriteString`.
   - **Trade-off:** `strings.Builder` is clearer and avoids quadratic copying when building strings across loops or a variable number of parts, but for a fixed 3-part template it adds `Builder` struct state and method calls for no allocation savings over `+`.

### Worked Example

For input `""` (empty string):
- Guard / `switch` resolves the recipient to `"you"`.
- Output: `"One for you, one for me."`

For input `"Alice"`:
- Guard / `switch` keeps `"Alice"`.
- Output: `"One for Alice, one for me."`
