//go:build !windows

package wot

// IsGameRunning always reports false on non-Windows platforms.
func IsGameRunning(_ string) (bool, []uint32, error) {
	return false, nil, nil
}
