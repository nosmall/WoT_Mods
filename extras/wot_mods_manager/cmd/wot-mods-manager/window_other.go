//go:build !windows

package main

import (
	"errors"
	"unsafe"

	"wot-mods-manager/internal/core"
)

func DetectWindowsLocale() string { return "en" }

func PickFolderDialog(_ unsafe.Pointer, _ string) (string, error) {
	return "", errors.New("folder picker is supported only on Windows")
}

func OpenURL(rawURL string) error {
	return core.ValidateBrowserURL(rawURL)
}

func OpenFolder(_ string) error {
	return errors.New("open folder is supported only on Windows")
}
