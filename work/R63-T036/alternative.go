package twofer

import "strings"

// ShareWith apportions the goods between two people using a pre-sized strings.Builder.
func ShareWith(name string) string {
	target := name
	switch name {
	case "":
		target = "you"
	}

	const prefix = "One for "
	const suffix = ", one for me."

	var b strings.Builder
	b.Grow(len(prefix) + len(target) + len(suffix))
	b.WriteString(prefix)
	b.WriteString(target)
	b.WriteString(suffix)
	return b.String()
}
