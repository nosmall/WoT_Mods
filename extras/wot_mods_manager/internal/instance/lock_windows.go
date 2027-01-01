//go:build windows

package instance

import (
	"errors"
	"sync"
	"time"

	"golang.org/x/sys/windows"
)

// ErrAlreadyRunning is returned when another copy of the Manager holds the mutex.
var ErrAlreadyRunning = errors.New("Nosmall WoT Mods Manager is already running")

const (
	mutexName     = `Local\NosmallWoTModsManager_SingleInstance`
	retryInterval = 100 * time.Millisecond
)

// MutexName returns the session-scoped single-instance mutex name.
func MutexName() string {
	return mutexName
}

// Acquire takes the named mutex, retrying for up to wait so a relaunched copy
// during self-update can take over cleanly while the previous process exits.
func Acquire(wait time.Duration) (func(), error) {
	return acquireByName(mutexName, wait)
}

func acquireByName(rawName string, wait time.Duration) (func(), error) {
	name, err := windows.UTF16PtrFromString(rawName)
	if err != nil {
		return nil, err
	}
	deadline := time.Now().Add(wait)
	for {
		h, err := windows.CreateMutex(nil, false, name)
		if err == nil {
			var once sync.Once
			return func() {
				once.Do(func() {
					_ = windows.CloseHandle(h)
				})
			}, nil
		}
		if h != 0 {
			_ = windows.CloseHandle(h)
		}
		if !errors.Is(err, windows.ERROR_ALREADY_EXISTS) {
			return nil, err
		}
		if wait <= 0 || time.Now().After(deadline) {
			return nil, ErrAlreadyRunning
		}
		time.Sleep(retryInterval)
	}
}
