package sublist

import "slices"

// Sublist checks the difference of two lists and
// returns equal, sublist, superlist or unequal according
// to their relation to each other.
func Sublist(l1, l2 []int) Relation {
	switch {
	case slices.Equal(l1, l2):
		return RelationEqual
	case contains(l1, l2):
		return RelationSuperlist
	case contains(l2, l1):
		return RelationSublist
	default:
		return RelationUnequal
	}
}

// contains reports whether candidate appears as a contiguous sub-slice of container.
// Because Sublist checks slices.Equal(l1, l2) first, contains only resolves strict
// containment where container is at least as long as candidate.
func contains(container, candidate []int) bool {
	if len(candidate) == 0 {
		return true
	}
	if len(candidate) > len(container) {
		return false
	}
	for start := range len(container) - len(candidate) + 1 {
		// Invariant: start <= len(container)-len(candidate), so the window end is always <= len(container).
		if slices.Equal(container[start:start+len(candidate)], candidate) {
			return true
		}
	}
	return false
}
