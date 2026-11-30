# Hints

## Strings, Bytes, and Runes in Go

In Go, a `string` is a read-only slice of bytes (`[]byte`), not an array of characters (`rune`). Indexing a string with `s[i]` returns a `byte` (`uint8`), and `len(s)` returns the number of **bytes**, not Unicode code points.

The reference approach indexes `diagram[y][x]` and measures `len(diagram[0])` directly as bytes. That works for `rectangles` because the input diagrams use 7-bit ASCII characters (`'+'`, `'-'`, `'|'`, `' '`), each of which occupies exactly one UTF-8 byte, so byte offsets match visual columns 1:1.

### Micro-example: ASCII Byte Indexing

```go
package main

import "fmt"

func main() {
	row := "+-+"
	fmt.Printf("bytes=%d col1=%q isPlus=%t\n", len(row), row[1], row[2] == '+')
}
```

Expected output:

```text
bytes=3 col1='-' isPlus=true
```

### Pitfall: Multi-byte UTF-8 Characters Break Column Alignment

If a diagram contained a multi-byte UTF-8 character—such as the box-drawing character `'─'` (U+2500, 3 UTF-8 bytes)—`len(row)` and `row[i]` would count bytes instead of visual columns, shifting every subsequent index:

```go
package main

import (
	"fmt"
	"unicode/utf8"
)

func main() {
	row := "+─+"
	fmt.Printf("bytes=%d runes=%d col1_byte=0x%x\n", len(row), utf8.RuneCountInString(row), row[1])
}
```

Expected output:

```text
bytes=5 runes=3 col1_byte=0xe2
```

Here, `"+─+"` has `3` runes (visual columns) but `5` bytes, and `row[1]` reads only the first UTF-8 byte (`0xe2`) rather than `'─'`. If an exercise ever requires non-ASCII grid indexing by column, convert each line to `[]rune(line)` first.

### Reference

- [Go Blog: Strings, bytes, runes and characters in Go](https://go.dev/blog/strings)
- [Go Language Specification: String types](https://go.dev/ref/spec#String_types)
