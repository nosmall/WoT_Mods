package wot

import (
	"archive/zip"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"encoding/xml"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"

	"wot-mods-manager/internal/core"
)

var (
	pathsModsRe = regexp.MustCompile(`(?i)^\.?[/\\]?mods[/\\](\d+\.\d+\.\d+\.\d+)[/\\]?$`)
	versionRe   = regexp.MustCompile(`\b(\d+\.\d+\.\d+\.\d+)\b`)
)

// ValidateWotDir verifies that wotDir looks like a real World of Tanks folder.
func ValidateWotDir(wotDir string) error {
	if strings.TrimSpace(wotDir) == "" {
		return errors.New("WoT directory is empty")
	}
	info, err := os.Stat(wotDir)
	if err != nil || !info.IsDir() {
		return fmt.Errorf("WoT directory does not exist: %s", wotDir)
	}
	hasPaths := fileExists(filepath.Join(wotDir, "paths.xml"))
	hasVersion := fileExists(filepath.Join(wotDir, "version.xml"))
	hasExe := fileExists(filepath.Join(wotDir, "WorldOfTanks.exe")) ||
		fileExists(filepath.Join(wotDir, "win64", "WorldOfTanks.exe"))
	if !hasExe {
		return errors.New("WorldOfTanks.exe not found in selected folder")
	}
	if !hasPaths && !hasVersion {
		return errors.New("neither paths.xml nor version.xml found in selected folder")
	}
	return nil
}

type pathsXML struct {
	Paths struct {
		Path []string `xml:"Path"`
	} `xml:"Paths"`
}

type versionXML struct {
	Version string `xml:"version"`
}

// ResolveActiveGameVersion determines the active WoT version folder under mods/.
// It prefers paths.xml (engine source of truth) and falls back to version.xml.
func ResolveActiveGameVersion(wotDir string) (version, modsDir, source string, err error) {
	pathsFile := filepath.Join(wotDir, "paths.xml")
	if raw, readErr := os.ReadFile(pathsFile); readErr == nil {
		var parsed pathsXML
		if xmlErr := xml.Unmarshal(raw, &parsed); xmlErr == nil {
			for _, p := range parsed.Paths.Path {
				trimmed := strings.TrimSpace(p)
				if m := pathsModsRe.FindStringSubmatch(trimmed); len(m) == 2 {
					ver := m[1]
					return ver, filepath.Join(wotDir, "mods", ver), "paths.xml", nil
				}
			}
		}
	}

	versionFile := filepath.Join(wotDir, "version.xml")
	if raw, readErr := os.ReadFile(versionFile); readErr == nil {
		var parsed versionXML
		if xmlErr := xml.Unmarshal(raw, &parsed); xmlErr == nil {
			if m := versionRe.FindStringSubmatch(parsed.Version); len(m) == 2 {
				ver := m[1]
				return ver, filepath.Join(wotDir, "mods", ver), "version.xml", nil
			}
		}
	}

	return "", "", "", errors.New("could not determine active WoT version from paths.xml or version.xml")
}

type modMetaXML struct {
	ID      string `xml:"id"`
	Version string `xml:"version"`
}

// InspectWotMod opens a .wotmod ZIP archive, reads meta.xml, and computes SHA-256.
func InspectWotMod(path, versionFolder string) (core.InstalledPkg, error) {
	info, err := os.Stat(path)
	if err != nil {
		return core.InstalledPkg{}, err
	}
	pkg := core.InstalledPkg{
		FilePath:      path,
		FileName:      filepath.Base(path),
		SizeBytes:     info.Size(),
		VersionFolder: versionFolder,
	}

	digest, err := sha256File(path)
	if err != nil {
		return core.InstalledPkg{}, err
	}
	pkg.SHA256 = digest

	zr, err := zip.OpenReader(path)
	if err != nil {
		return pkg, fmt.Errorf("open .wotmod ZIP %q: %w", pkg.FileName, err)
	}
	defer zr.Close()

	for _, f := range zr.File {
		if strings.EqualFold(strings.TrimLeft(f.Name, "./\\"), "meta.xml") {
			rc, err := f.Open()
			if err != nil {
				return pkg, err
			}
			raw, readErr := io.ReadAll(io.LimitReader(rc, 64*1024))
			_ = rc.Close()
			if readErr != nil {
				return pkg, readErr
			}
			var meta modMetaXML
			if xmlErr := xml.Unmarshal(raw, &meta); xmlErr == nil {
				pkg.ID = strings.TrimSpace(meta.ID)
				pkg.Version = strings.TrimSpace(meta.Version)
			}
			return pkg, nil
		}
	}
	return pkg, fmt.Errorf("meta.xml missing in %q", pkg.FileName)
}

// ScanActiveMods lists and inspects every *.wotmod inside <wotDir>/mods/<activeVer>/.
func ScanActiveMods(wotDir, activeVer string) ([]core.InstalledPkg, error) {
	dir := filepath.Join(wotDir, "mods", activeVer)
	entries, err := os.ReadDir(dir)
	if err != nil {
		if os.IsNotExist(err) {
			return []core.InstalledPkg{}, nil
		}
		return nil, err
	}
	out := make([]core.InstalledPkg, 0)
	for _, e := range entries {
		if e.IsDir() || !strings.HasSuffix(strings.ToLower(e.Name()), ".wotmod") {
			continue
		}
		full := filepath.Join(dir, e.Name())
		pkg, err := InspectWotMod(full, activeVer)
		if err != nil {
			// Keep entry without metadata so UI/diagnostics still know the file exists.
			pkg.FilePath = full
			pkg.FileName = e.Name()
			pkg.VersionFolder = activeVer
		}
		out = append(out, pkg)
	}
	sort.Slice(out, func(i, j int) bool { return out[i].FileName < out[j].FileName })
	return out, nil
}

// ScanStaleFolders finds owned nosmall.* .wotmod files left behind in older mods/<ver>/ folders.
func ScanStaleFolders(wotDir, activeVer string) ([]core.StaleFolder, error) {
	modsRoot := filepath.Join(wotDir, "mods")
	entries, err := os.ReadDir(modsRoot)
	if err != nil {
		if os.IsNotExist(err) {
			return []core.StaleFolder{}, nil
		}
		return nil, err
	}
	out := make([]core.StaleFolder, 0)
	for _, e := range entries {
		if !e.IsDir() {
			continue
		}
		name := e.Name()
		if name == activeVer || !core.IsSafeVersionFolderName(name) {
			continue
		}
		folderPath := filepath.Join(modsRoot, name)
		subEntries, err := os.ReadDir(folderPath)
		if err != nil {
			continue
		}
		var owned []string
		for _, se := range subEntries {
			if se.IsDir() || !strings.HasSuffix(strings.ToLower(se.Name()), ".wotmod") {
				continue
			}
			full := filepath.Join(folderPath, se.Name())
			if isOwnedWotMod(full, se.Name()) {
				owned = append(owned, se.Name())
			}
		}
		if len(owned) > 0 {
			sort.Strings(owned)
			out = append(out, core.StaleFolder{
				Version: name,
				Path:    folderPath,
				Files:   owned,
			})
		}
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Version < out[j].Version })
	return out, nil
}

func isOwnedWotMod(fullPath, fileName string) bool {
	if pkg, err := InspectWotMod(fullPath, ""); err == nil && pkg.ID != "" {
		return strings.HasPrefix(strings.ToLower(pkg.ID), "nosmall.")
	}
	return strings.HasPrefix(strings.ToLower(fileName), "nosmall.")
}

// ResolveModConfigPaths returns both persistent %APPDATA% and legacy config dirs.
func ResolveModConfigPaths(wotDir, slug string) (appDataDir, legacyDir string) {
	if err := core.ValidateSafeFilename(slug); err != nil {
		return "", ""
	}
	if appData := os.Getenv("APPDATA"); appData != "" {
		appDataDir = filepath.Join(appData, "Wargaming.net", "WorldOfTanks", "mods", "nosmall", slug)
	}
	if wotDir != "" {
		legacyDir = filepath.Join(wotDir, "mods", "configs", "nosmall", slug)
	}
	return appDataDir, legacyDir
}

// HasModConfig reports whether either persistent or legacy config folder exists.
func HasModConfig(wotDir, slug string) bool {
	appDir, legacyDir := ResolveModConfigPaths(wotDir, slug)
	return dirExists(appDir) || dirExists(legacyDir)
}

func sha256File(path string) (string, error) {
	f, err := os.Open(path)
	if err != nil {
		return "", err
	}
	defer f.Close()
	h := sha256.New()
	if _, err := io.Copy(h, f); err != nil {
		return "", err
	}
	return hex.EncodeToString(h.Sum(nil)), nil
}

// ReadSchemaFromWotMod reads an optional root config_schema.json inside a .wotmod ZIP.
func ReadSchemaFromWotMod(wotModPath string) (*core.ConfigSchema, error) {
	zr, err := zip.OpenReader(wotModPath)
	if err != nil {
		return nil, err
	}
	defer zr.Close()
	for _, f := range zr.File {
		if strings.EqualFold(strings.TrimLeft(f.Name, "./\\"), "config_schema.json") {
			rc, err := f.Open()
			if err != nil {
				return nil, err
			}
			raw, readErr := io.ReadAll(io.LimitReader(rc, 256*1024))
			_ = rc.Close()
			if readErr != nil {
				return nil, readErr
			}
			var schema core.ConfigSchema
			if err := json.Unmarshal(raw, &schema); err != nil {
				return nil, err
			}
			if schema.SchemaVersion < 1 || len(schema.Sections) == 0 {
				return nil, errors.New("invalid embedded config_schema.json")
			}
			return &schema, nil
		}
	}
	return nil, os.ErrNotExist
}

// FindInstalledModSchema locates an installed .wotmod by ID and returns its embedded schema.
func FindInstalledModSchema(wotDir, activeVer, modID string) *core.ConfigSchema {
	if wotDir == "" || activeVer == "" || modID == "" {
		return nil
	}
	pkgs, err := ScanActiveMods(wotDir, activeVer)
	if err != nil {
		return nil
	}
	for _, pkg := range pkgs {
		if strings.EqualFold(pkg.ID, modID) {
			if schema, err := ReadSchemaFromWotMod(pkg.FilePath); err == nil {
				return schema
			}
		}
	}
	return nil
}

// HasModConfigDir reports whether dir exists and is a directory.
func HasModConfigDir(dir string) bool {
	return dirExists(dir)
}

func fileExists(path string) bool {
	info, err := os.Stat(path)
	return err == nil && !info.IsDir()
}

func dirExists(path string) bool {
	if path == "" {
		return false
	}
	info, err := os.Stat(path)
	return err == nil && info.IsDir()
}
