//go:build windows

package instance

import (
	"errors"
	"testing"
	"time"
)

func TestAcquireSingleInstance(t *testing.T) {
	release, err := Acquire(0)
	if err != nil {
		t.Fatalf("first Acquire failed: %v", err)
	}
	if _, err := Acquire(0); !errors.Is(err, ErrAlreadyRunning) {
		release()
		t.Fatalf("expected ErrAlreadyRunning, got %v", err)
	}
	release()
	// Calling release twice must be safe (idempotent).
	release()

	release2, err := Acquire(200 * time.Millisecond)
	if err != nil {
		t.Fatalf("re-Acquire after release failed: %v", err)
	}
	release2()
}
