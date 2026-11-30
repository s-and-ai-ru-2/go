# Hints

## General

- Trim leading and trailing whitespace before checking whether a remark is silent (`""`) or ends with `"?"`.
- Check for silence first, then handle the combination of yelling and asking a question before checking plain yelling or plain questions.

## Common Pitfall: Yelling Without Letters

A common mistake is defining "yelling" solely as:

```go
strings.ToUpper(remark) == remark
```

Because digits, spaces, and punctuation are unchanged by `strings.ToUpper`, inputs that contain **no letters** satisfy `strings.ToUpper(remark) == remark` even though nobody is yelling.

### Diagnostic Input

Try tracing your implementation on a minimal non-letter input such as `"4?"` or `"1"`:

- `Hey("4?")` should return `"Sure."` (it ends with `?` and contains no uppercase letters, so it is a question, not a forceful/yelled question).
- `Hey("1")` or `Hey("1, 2, 3")` should return `"Whatever."` (it contains no letters, so it is not yelling).

To satisfy the contract, a remark counts as yelling only when it has no lowercase letters **and** contains at least one cased letter (for example, checking that the lowercased and uppercased forms differ, or checking runes with `unicode.IsLetter` and `unicode.IsUpper`).
