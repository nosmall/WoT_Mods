//go:build windows

package wot

import (
	"path/filepath"
	"strings"
	"unsafe"

	"golang.org/x/sys/windows"
)

var wotExeNames = map[string]bool{
	"worldoftanks.exe":   true,
	"worldoftanks32.exe": true,
}

// IsGameRunning reports whether WorldOfTanks.exe is currently running.
func IsGameRunning(_ string) (bool, []uint32, error) {
	snap, err := windows.CreateToolhelp32Snapshot(windows.TH32CS_SNAPPROCESS, 0)
	if err != nil {
		return false, nil, err
	}
	defer windows.CloseHandle(snap)

	var entry windows.ProcessEntry32
	entry.Size = uint32(unsafe.Sizeof(entry))
	if err := windows.Process32First(snap, &entry); err != nil {
		return false, nil, err
	}
	var pids []uint32
	for {
		name := strings.ToLower(filepath.Base(windows.UTF16ToString(entry.ExeFile[:])))
		if wotExeNames[name] {
			pids = append(pids, entry.ProcessID)
		}
		if err := windows.Process32Next(snap, &entry); err != nil {
			break
		}
	}
	return len(pids) > 0, pids, nil
}
