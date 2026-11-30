package resistorcolorduo

var colorMap = map[string]int{
	"black":  0,
	"brown":  1,
	"red":    2,
	"orange": 3,
	"yellow": 4,
	"green":  5,
	"blue":   6,
	"violet": 7,
	"grey":   8,
	"white":  9,
}

// Value returns the resistance value of a resistor with the given color bands.
// Invariant: resistor-color-duo evaluates only the first two color bands as the
// tens and ones digits (tens*10 + ones); any additional color bands beyond the
// first two are intentionally ignored.
func Value(colors []string) int {
	tens := colorMap[colors[0]]
	ones := colorMap[colors[1]]
	return tens*10 + ones
}
