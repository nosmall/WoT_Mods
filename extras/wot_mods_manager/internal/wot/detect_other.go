//go:build !windows

package wot

import "wot-mods-manager/internal/core"

// DetectInstallations returns nil on non-Windows platforms.
func DetectInstallations() []core.DetectedInstall {
	return nil
}
