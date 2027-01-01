//go:build !windows

package selfupdate

import "os/exec"

// RelaunchNewBinary starts exePath without waiting for completion.
func RelaunchNewBinary(exePath string) error {
	return exec.Command(exePath).Start()
}
