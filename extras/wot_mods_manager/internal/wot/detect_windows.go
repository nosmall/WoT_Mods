//go:build windows

package wot

import (
	"os"
	"path/filepath"
	"strings"

	"golang.org/x/sys/windows/registry"

	"wot-mods-manager/internal/core"
)

// DetectInstallations discovers valid World of Tanks directories from WGC app
// metadata, Windows Uninstall registry keys, and standard game paths.
func DetectInstallations() []core.DetectedInstall {
	seen := make(map[string]bool)
	out := make([]core.DetectedInstall, 0)

	add := func(rawPath, source string) {
		p := filepath.Clean(strings.Trim(strings.TrimSpace(rawPath), `"`))
		if p == "" || p == "." {
			return
		}
		key := strings.ToLower(p)
		if seen[key] {
			return
		}
		if err := ValidateWotDir(p); err != nil {
			return
		}
		ver, _, _, _ := ResolveActiveGameVersion(p)
		seen[key] = true
		out = append(out, core.DetectedInstall{Path: p, Source: source, Version: ver})
	}

	// 1. Wargaming Game Center metadata files under %ProgramData%.
	if progData := os.Getenv("ProgramData"); progData != "" {
		appsDir := filepath.Join(progData, "Wargaming.net", "GameCenter", "apps")
		entries, err := os.ReadDir(appsDir)
		if err == nil {
			for _, e := range entries {
				name := strings.ToLower(e.Name())
				if !strings.Contains(name, "wot") {
					continue
				}
				raw, err := os.ReadFile(filepath.Join(appsDir, e.Name()))
				if err != nil {
					continue
				}
				for _, line := range strings.Split(string(raw), "\n") {
					add(line, "wgc")
				}
			}
		}
	}

	// 2. Windows Uninstall registry keys.
	roots := []struct {
		key  registry.Key
		path string
	}{
		{registry.LOCAL_MACHINE, `SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall`},
		{registry.LOCAL_MACHINE, `SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall`},
		{registry.CURRENT_USER, `SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall`},
	}
	for _, r := range roots {
		base, err := registry.OpenKey(r.key, r.path, registry.ENUMERATE_SUB_KEYS)
		if err != nil {
			continue
		}
		subNames, _ := base.ReadSubKeyNames(-1)
		_ = base.Close()
		for _, sub := range subNames {
			k, err := registry.OpenKey(r.key, r.path+`\`+sub, registry.QUERY_VALUE)
			if err != nil {
				continue
			}
			disp, _, _ := k.GetStringValue("DisplayName")
			loc, _, _ := k.GetStringValue("InstallLocation")
			_ = k.Close()
			low := strings.ToLower(disp)
			if strings.Contains(low, "world of tanks") && loc != "" {
				add(loc, "registry")
			}
		}
	}

	// 3. Common default installation paths across C:–F:.
	for _, drive := range []string{`C:\`, `D:\`, `E:\`, `F:\`} {
		for _, sub := range []string{
			`Games\World_of_Tanks_EU`,
			`Games\World_of_Tanks`,
			`Games\World_of_Tanks_NA`,
			`Games\World_of_Tanks_ASIA`,
			`World_of_Tanks_EU`,
			`World_of_Tanks`,
		} {
			add(filepath.Join(drive, sub), "default")
		}
	}

	return out
}
