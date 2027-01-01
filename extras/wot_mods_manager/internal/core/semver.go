package core

import (
	"fmt"
	"strconv"
	"strings"
)

// SemVer represents a X.Y.Z semantic version.
type SemVer struct {
	Major int
	Minor int
	Patch int
}

// ParseSemVer parses "X.Y.Z" (optionally prefixed with "v").
func ParseSemVer(raw string) (SemVer, error) {
	s := strings.TrimSpace(raw)
	s = strings.TrimPrefix(s, "v")
	s = strings.TrimPrefix(s, "V")
	if idx := strings.IndexByte(s, '+'); idx >= 0 {
		s = s[:idx]
	}
	if idx := strings.IndexByte(s, '-'); idx >= 0 {
		s = s[:idx]
	}
	parts := strings.Split(s, ".")
	if len(parts) != 3 {
		return SemVer{}, fmt.Errorf("invalid SemVer %q: expected X.Y.Z", raw)
	}
	nums := [3]int{}
	for i, p := range parts {
		if p == "" {
			return SemVer{}, fmt.Errorf("invalid SemVer %q: empty segment", raw)
		}
		n, err := strconv.Atoi(p)
		if err != nil || n < 0 {
			return SemVer{}, fmt.Errorf("invalid SemVer %q: bad number %q", raw, p)
		}
		nums[i] = n
	}
	return SemVer{Major: nums[0], Minor: nums[1], Patch: nums[2]}, nil
}

// CompareSemVer returns -1 if a < b, 0 if a == b, +1 if a > b.
func CompareSemVer(a, b SemVer) int {
	switch {
	case a.Major != b.Major:
		return cmpInt(a.Major, b.Major)
	case a.Minor != b.Minor:
		return cmpInt(a.Minor, b.Minor)
	default:
		return cmpInt(a.Patch, b.Patch)
	}
}

// CompareSemVerStrings parses and compares two SemVer strings.
func CompareSemVerStrings(a, b string) (int, error) {
	va, err := ParseSemVer(a)
	if err != nil {
		return 0, err
	}
	vb, err := ParseSemVer(b)
	if err != nil {
		return 0, err
	}
	return CompareSemVer(va, vb), nil
}

// WoTVersion represents a 4-part World of Tanks client version (A.B.C.D).
type WoTVersion struct {
	Parts [4]int
}

// ParseWoTVersion parses "A.B.C.D".
func ParseWoTVersion(raw string) (WoTVersion, error) {
	s := strings.TrimSpace(raw)
	parts := strings.Split(s, ".")
	if len(parts) != 4 {
		return WoTVersion{}, fmt.Errorf("invalid WoT version %q: expected A.B.C.D", raw)
	}
	var out WoTVersion
	for i, p := range parts {
		n, err := strconv.Atoi(p)
		if err != nil || n < 0 {
			return WoTVersion{}, fmt.Errorf("invalid WoT version %q: bad segment %q", raw, p)
		}
		out.Parts[i] = n
	}
	return out, nil
}

// CompareWoTVersion returns -1, 0, or +1.
func CompareWoTVersion(a, b WoTVersion) int {
	for i := 0; i < 4; i++ {
		if a.Parts[i] != b.Parts[i] {
			return cmpInt(a.Parts[i], b.Parts[i])
		}
	}
	return 0
}

// IsWoTPatchMismatch reports whether gameVer differs from verifiedVer.
// When either value is empty, it returns false to avoid spurious warnings.
func IsWoTPatchMismatch(gameVer, verifiedVer string) bool {
	g := strings.TrimSpace(gameVer)
	v := strings.TrimSpace(verifiedVer)
	if g == "" || v == "" {
		return false
	}
	return g != v
}

func cmpInt(a, b int) int {
	if a < b {
		return -1
	}
	if a > b {
		return 1
	}
	return 0
}
