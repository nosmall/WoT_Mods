//go:build !windows

package instance

import (
	"errors"
	"time"
)

// ErrAlreadyRunning is returned when another copy of the Manager holds the mutex.
var ErrAlreadyRunning = errors.New("Nosmall WoT Mods Manager is already running")

// MutexName returns the session-scoped single-instance mutex name.
func MutexName() string {
	return "Local\\NosmallWoTModsManager_SingleInstance"
}

// Acquire is a no-op on non-Windows platforms.
func Acquire(_ time.Duration) (func(), error) {
	return func() {}, nil
}
