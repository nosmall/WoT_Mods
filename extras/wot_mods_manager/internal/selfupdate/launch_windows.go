//go:build windows

package selfupdate

import (
	"os/exec"
	"syscall"
)

// RelaunchNewBinary starts the replaced executable detached so the current
// process can close its window and exit cleanly.
func RelaunchNewBinary(exePath string) error {
	cmd := exec.Command(exePath)
	cmd.SysProcAttr = &syscall.SysProcAttr{
		CreationFlags: syscall.CREATE_NEW_PROCESS_GROUP,
	}
	return cmd.Start()
}
