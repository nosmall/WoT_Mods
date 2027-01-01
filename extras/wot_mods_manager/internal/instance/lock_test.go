//go:build windows

package instance

import (
	"errors"
	"fmt"
	"os"
	"testing"
	"time"
)

func TestAcquireSingleInstance(t *testing.T) {
	testMutex := fmt.Sprintf(`Local\NosmallWoTModsManager_Test_%d_%d`, os.Getpid(), time.Now().UnixNano())
	release, err := acquireByName(testMutex, 0)
	if err != nil {
		t.Fatalf("first acquireByName failed: %v", err)
	}
	if _, err := acquireByName(testMutex, 0); !errors.Is(err, ErrAlreadyRunning) {
		release()
		t.Fatalf("expected ErrAlreadyRunning, got %v", err)
	}
	release()
	// Calling release twice must be safe (idempotent).
	release()

	release2, err := acquireByName(testMutex, 200*time.Millisecond)
	if err != nil {
		t.Fatalf("re-acquire after release failed: %v", err)
	}
	release2()
}
