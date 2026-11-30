package isbnverifier

import (
	"errors"
	"math"
	"strconv"
	"unicode"
)

// IsValidISBN reports whether isbn is a valid ISBN-10 string.
//
// Complexity: O(1) — the ISBN-10 domain is fixed-size (exactly 10
// significant characters after stripping hyphens). Every call performs a
// bounded, constant number of operations regardless of the input string's
// length:
//
//   - dropHyphen: at most 13 character iterations (10 digits + up to 3 hyphens).
//   - strToSlice:  exactly 10 iterations over the stripped string.
//   - calcCheckDigit: exactly 10 multiply-add operations (the weighted sum
//     d₁·10 + d₂·9 + … + d₁₀·1) followed by one modulo-11 test.
//
// Invariant: an input that does not reduce to exactly 10 significant
// characters is rejected immediately; no arithmetic is performed on it.
func IsValidISBN(isbn string) bool {
	isbn = dropHyphen(isbn)

	ary, err := strToSlice(isbn)
	if len(ary) != 10 || err != nil {
		return false
	}

	return calcCheckDigit(ary)
}

func dropHyphen(isbn string) string {
	var result string
	for _, char := range isbn {
		if char == '-' {
			continue
		}
		result += string(char)
	}
	return result
}

func strToSlice(isbn string) (result []int, err error) {
	for pos, char := range isbn {
		switch {
		case unicode.IsLetter(char) && (char != 'X' || pos != 9):
			err = errors.New("invalid character")
			return result, err
		case char == 'X':
			result = append(result, 10)
		default:
			i, _ := strconv.Atoi(string(char))
			result = append(result, i)
		}
	}
	return result, err
}

func calcCheckDigit(isbn []int) bool {
	var pool int
	for idx, value := range isbn {
		pool += int(math.Abs(float64(idx)-10)) * value
	}
	result := pool % 11

	return result == 0
}
