package grains

import "errors"

// Alternative implementation for R63-T046 (kept out of the exercise tree).
//
// The reference (.meta/example.go) computes each square with a bit shift and
// the total with the closed form 2^64 - 1. This version instead *materialises
// the board*: a [64]uint64 array filled by repeated doubling, indexed for
// Square and summed for Total. Same contract, different representation and
// control flow (a table lookup plus an O(64) fold instead of O(1) arithmetic).

var board = func() (b [64]uint64) {
	b[0] = 1
	for i := 1; i < len(b); i++ {
		b[i] = b[i-1] * 2
	}
	return b
}()

var errSquare = errors.New("square must be between 1 and 64")

func Square(number int) (uint64, error) {
	if number < 1 || number > len(board) {
		return 0, errSquare
	}
	return board[number-1], nil
}

func Total() uint64 {
	var sum uint64
	for _, grains := range board {
		sum += grains // never overflows: the running sum is always 2^k - 1
	}
	return sum
}
