# Hints

## General

- Trial division is enough: divide by a candidate for as long as it goes in evenly, then move on to the next candidate.
- You only need candidates up to the square root of what is left; anything greater than `1` that remains at the end is itself prime.
- The input is an `int64` and so are the factors, so there is no text handling (no `rune` versus `byte` questions) in this exercise.

## Go-specific: building the result slice

The construct that matters here is how you start and grow the `[]int64` you return.
A common approach starts from an empty slice literal and grows it with [`append`][append]:

```go
package main

import "fmt"

func main() {
	factors := []int64{} // the reference's starting value
	fmt.Println(len(factors), factors == nil)
	factors = append(factors, 2)
	factors = append(factors, 2)
	fmt.Println(factors, len(factors))
}
```

Output:

```text
0 false
[2 2] 2
```

`append` may allocate a new backing array when the slice is full, so always use its return value (`factors = append(factors, …)`).

### Pitfall: `nil` versus empty for the input `1`

`1` has no prime factors, so your function returns a slice with no elements.
Whether that slice is `nil` depends on how you declared it: the [zero value][zero-value] of a [slice type][slice-types] is `nil`, while `[]int64{}` is an empty slice that is _not_ `nil`.

```go
package main

import (
	"fmt"
	"reflect"
	"slices"
)

func main() {
	var none []int64   // zero value of a slice type: nil
	empty := []int64{} // empty, but not nil
	fmt.Printf("%#v %#v\n", none, empty)
	fmt.Println(len(none), len(empty))
	fmt.Println(slices.Equal(none, empty), reflect.DeepEqual(none, empty))
}
```

Output:

```text
[]int64(nil) []int64{}
0 0
true false
```

Both have length `0`, and [`slices.Equal`][slices-equal] (which this exercise's tests use) only compares lengths and elements, so either passes the "no factors" case.
`reflect.DeepEqual` and `%#v` do tell them apart, so a test or a caller that relies on those sees a difference; starting from `[]int64{}` makes "no factors" print and compare the same way as an empty expected value.

One more aliasing note: the tests sort the slice you return in place.
Return a fresh slice from every call rather than a shared or cached one, or a caller's sort would reorder your copy too.

[append]: https://go.dev/ref/spec#Appending_and_copying_slices
[zero-value]: https://go.dev/ref/spec#The_zero_value
[slice-types]: https://go.dev/ref/spec#Slice_types
[slices-equal]: https://pkg.go.dev/slices#Equal
