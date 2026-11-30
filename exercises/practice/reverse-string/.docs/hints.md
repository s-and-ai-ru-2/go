# Hints

## General

- In Go, a `string` is a read-only slice of bytes, typically encoded as UTF-8.
- An ASCII character fits in a single byte (values 0–127), but many Unicode characters (such as accented letters, non-Latin alphabets, and symbols) require multiple bytes (up to 4 bytes per code point).

## Common Pitfall: Reversing Bytes Instead of Runes

A common mistake is treating a string as a slice of bytes (`[]byte(s)`) and swapping individual bytes:

```go
// Flawed approach: reverses raw bytes
bytes := []byte(s)
for i, j := 0, len(bytes)-1; i < j; i, j = i+1, j-1 {
    bytes[i], bytes[j] = bytes[j], bytes[i]
}
```

While this approach works for purely ASCII text (like `"robot"` or `"drawer"`), it breaks multi-byte UTF-8 sequences by reversing the raw bytes within each character. This corrupts the characters and produces invalid UTF-8.

### Diagnostic Input

Consider reversing a short string containing multi-byte characters:

- `"子猫"` (where `"子"` is 3 bytes `\xe5\xad\x90` and `"猫"` is 3 bytes `\xe7\x8c\xab`):
  - Expected: `"猫子"`
  - Byte reversal: `\xab\x8c\xe7\x90\xad\xe5` (corrupted/invalid UTF-8).
- Minimal diagnostic input: A single 2-byte rune like `"é"` (`\xc3\xa9`). Reversing raw bytes yields `\xa9\xc3`, which is invalid UTF-8.

To preserve multi-byte characters when reversing, convert the string into a slice of Unicode code points (`rune`) before reversing.
