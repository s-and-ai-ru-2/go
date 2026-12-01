# Hints

## General

- You need to invert the `map[int][]string` input into a `map[string]int` where each letter key is lowercase.
- `strings.ToLower` handles converting each letter string before inserting it into the output map.

## Go Construct: Map Zero Values and `make` Initialization

In Go, the zero value of a `map` type (`map[string]int`) is `nil`. A `nil` map behaves like an empty map when reading (returning the value type's zero value, `0` for `int`), **but writing to a `nil` map panics at runtime** (`assignment to entry in nil map`).

Because `Transform` populates a new `map[string]int`, you must initialize it with `make(map[string]int)` before assigning keys. (In contrast, rune-vs-byte indexing and slice aliasing are not involved here because `strings.ToLower` operates on whole `string` values and each key is overwritten rather than mutated via a shared slice.)

### Micro-Example: Initialized Map (`make`)

```go
package main

import "fmt"

func main() {
	out := make(map[string]int)
	out["a"] = 1
	fmt.Println(len(out), out["a"], out["missing"])
}
```

Expected output:

```text
1 1 0
```

### Contrasting Pitfall: Writing to a `nil` Zero-Value Map

```go
package main

import "fmt"

func main() {
	var out map[string]int // zero value is nil
	fmt.Println("read missing key:", out["a"])
	out["a"] = 1 // panics: assignment to entry in nil map
}
```

Expected outcome:

- Reading `out["a"]` prints `read missing key: 0` (does not panic).
- Assigning `out["a"] = 1` panics with `panic: assignment to entry in nil map`.

### Language Reference

- [The Go Programming Language Specification — The zero value](https://go.dev/ref/spec#The_zero_value)
- [Go Maps in Action](https://go.dev/blog/maps)
