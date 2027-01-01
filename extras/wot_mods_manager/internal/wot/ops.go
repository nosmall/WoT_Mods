package wot

import (
	"archive/zip"
	"context"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
	"time"

	"wot-mods-manager/internal/core"
	"wot-mods-manager/internal/github"
	"wot-mods-manager/internal/storage"
)

const maxExtractedPkgBytes = 25 * 1024 * 1024

// ErrGameRunning is returned before any mutating operation while WorldOfTanks.exe is active.
var ErrGameRunning = errors.New("World of Tanks is currently running; close the game first")

// Ops executes safe, atomic mod and menu operations inside a WoT directory.
type Ops struct {
	IsRunningFn func(wotDir string) (bool, []uint32, error)
}

// NewOps creates an Ops instance using real OS process detection.
func NewOps() *Ops {
	return &Ops{IsRunningFn: IsGameRunning}
}

func (o *Ops) ensureGameClosed(wotDir string) error {
	check := o.IsRunningFn
	if check == nil {
		check = IsGameRunning
	}
	running, _, err := check(wotDir)
	if err != nil {
		return fmt.Errorf("check running game process: %w", err)
	}
	if running {
		return ErrGameRunning
	}
	return nil
}

func activeModsDir(wotDir, activeVer string) (string, error) {
	if !core.IsSafeVersionFolderName(activeVer) {
		return "", fmt.Errorf("invalid WoT version folder %q", activeVer)
	}
	dir := filepath.Join(wotDir, "mods", activeVer)
	if err := core.ValidatePathWithin(filepath.Join(wotDir, "mods"), dir); err != nil {
		return "", err
	}
	return dir, nil
}

// InstallOrUpdateMod downloads, verifies, atomically deploys a single owned mod,
// and removes any previous/duplicate versions with the same <id>.
func (o *Ops) InstallOrUpdateMod(ctx context.Context, client *github.Client, wotDir, activeVer string, mod core.ManifestMod) error {
	if err := o.ensureGameClosed(wotDir); err != nil {
		return err
	}
	if err := core.ValidateOwnModID(mod.ID); err != nil {
		return err
	}
	if err := core.ValidateSafeFilename(mod.AssetName); err != nil {
		return err
	}
	modsDir, err := activeModsDir(wotDir, activeVer)
	if err != nil {
		return err
	}
	if err := os.MkdirAll(modsDir, 0o755); err != nil {
		return err
	}

	destPath := filepath.Join(modsDir, mod.AssetName)
	if err := core.ValidatePathWithin(modsDir, destPath); err != nil {
		return err
	}

	tmpFile, err := os.CreateTemp(modsDir, ".wotmm-stage-*")
	if err != nil {
		return err
	}
	tmpPath := tmpFile.Name()
	_ = tmpFile.Close()
	defer os.Remove(tmpPath)

	if err := client.DownloadVerified(ctx, mod.DownloadURL, tmpPath, mod.SHA256, github.MaxArtifactBytes); err != nil {
		return fmt.Errorf("download %s: %w", mod.Name, err)
	}
	pkg, err := InspectWotMod(tmpPath, activeVer)
	if err != nil {
		return fmt.Errorf("invalid .wotmod %s: %w", mod.AssetName, err)
	}
	if !strings.EqualFold(pkg.ID, mod.ID) {
		return fmt.Errorf("package ID mismatch: got %q, expected %q", pkg.ID, mod.ID)
	}

	existing, err := ScanActiveMods(wotDir, activeVer)
	if err != nil {
		return err
	}

	if err := os.Rename(tmpPath, destPath); err != nil {
		return fmt.Errorf("activate %s: %w", mod.AssetName, err)
	}

	// Remove older/duplicate files with the exact same mod ID.
	for _, old := range existing {
		if strings.EqualFold(old.ID, mod.ID) && !strings.EqualFold(old.FileName, mod.AssetName) {
			if err := core.ValidatePathWithin(modsDir, old.FilePath); err == nil {
				_ = os.Remove(old.FilePath)
			}
		}
	}
	return nil
}

// InstallOrUpdateMenu downloads menu_dependencies.zip, extracts and verifies the
// declared upstream .wotmod packages, removes superseded managed copies, and
// records ownership in state.ManagedMenuFiles.
func (o *Ops) InstallOrUpdateMenu(
	ctx context.Context,
	client *github.Client,
	wotDir, activeVer string,
	bundle core.ManifestMenuBundle,
	state *storage.State,
) error {
	if err := o.ensureGameClosed(wotDir); err != nil {
		return err
	}
	if len(bundle.Packages) == 0 {
		return errors.New("menu bundle contains no packages")
	}
	modsDir, err := activeModsDir(wotDir, activeVer)
	if err != nil {
		return err
	}
	if err := os.MkdirAll(modsDir, 0o755); err != nil {
		return err
	}

	stageDir, err := os.MkdirTemp("", "wotmm-menu-*")
	if err != nil {
		return err
	}
	defer os.RemoveAll(stageDir)

	zipPath := filepath.Join(stageDir, "menu.zip")
	if err := client.DownloadVerified(ctx, bundle.DownloadURL, zipPath, bundle.SHA256, github.MaxArtifactBytes); err != nil {
		return fmt.Errorf("download menu bundle: %w", err)
	}

	want := make(map[string]core.ManifestMenuPackage, len(bundle.Packages))
	for _, p := range bundle.Packages {
		if err := core.ValidateSafeFilename(p.Filename); err != nil {
			return err
		}
		if err := core.ValidateSHA256Hex(p.SHA256); err != nil {
			return err
		}
		want[p.Filename] = p
	}

	extracted := make(map[string]core.InstalledPkg, len(want))
	zr, err := zip.OpenReader(zipPath)
	if err != nil {
		return fmt.Errorf("open menu bundle ZIP: %w", err)
	}
	defer zr.Close()

	for _, f := range zr.File {
		pkgSpec, ok := want[f.Name]
		if !ok || f.FileInfo().IsDir() {
			continue
		}
		outPath := filepath.Join(stageDir, pkgSpec.Filename)
		if err := core.ValidatePathWithin(stageDir, outPath); err != nil {
			return err
		}
		if err := extractZipEntry(f, outPath, maxExtractedPkgBytes); err != nil {
			return fmt.Errorf("extract %s: %w", pkgSpec.Filename, err)
		}
		inspected, err := InspectWotMod(outPath, activeVer)
		if err != nil {
			return fmt.Errorf("invalid menu .wotmod %s: %w", pkgSpec.Filename, err)
		}
		if !strings.EqualFold(inspected.SHA256, pkgSpec.SHA256) {
			return fmt.Errorf("menu SHA-256 mismatch for %s", pkgSpec.Filename)
		}
		extracted[pkgSpec.Filename] = inspected
	}

	if len(extracted) != len(want) {
		return fmt.Errorf("menu bundle incomplete: extracted %d of %d packages", len(extracted), len(want))
	}

	if state.ManagedMenuFiles == nil {
		state.ManagedMenuFiles = make(map[string]core.ManagedMenuRecord)
	}
	existing, _ := ScanActiveMods(wotDir, activeVer)
	nowUTC := time.Now().UTC().Format(time.RFC3339)

	for _, spec := range bundle.Packages {
		src := filepath.Join(stageDir, spec.Filename)
		dst := filepath.Join(modsDir, spec.Filename)
		if err := core.ValidatePathWithin(modsDir, dst); err != nil {
			return err
		}
		if err := copyFileAtomic(src, dst); err != nil {
			return fmt.Errorf("install menu %s: %w", spec.Filename, err)
		}
		prefix := core.MenuPackagePrefix(spec.Filename)
		for _, old := range existing {
			if strings.EqualFold(old.FileName, spec.Filename) {
				continue
			}
			if !strings.HasPrefix(strings.ToLower(old.FileName), prefix) {
				continue
			}
			// Remove superseded version only if previously managed by this tool.
			if _, wasManaged := state.ManagedMenuFiles[old.FileName]; wasManaged {
				if err := core.ValidatePathWithin(modsDir, old.FilePath); err == nil {
					_ = os.Remove(old.FilePath)
				}
				delete(state.ManagedMenuFiles, old.FileName)
			}
		}
		ins := extracted[spec.Filename]
		state.ManagedMenuFiles[spec.Filename] = core.ManagedMenuRecord{
			Filename:    spec.Filename,
			SHA256:      ins.SHA256,
			PackageID:   ins.ID,
			Version:     ins.Version,
			InstalledAt: nowUTC,
		}
	}
	return nil
}

// UninstallMod removes all .wotmod files matching owned modID in activeVer.
// When deleteConfig is true, it also removes %APPDATA% and legacy config folders.
func (o *Ops) UninstallMod(wotDir, activeVer, modID, slug string, deleteConfig bool) (int, error) {
	if err := o.ensureGameClosed(wotDir); err != nil {
		return 0, err
	}
	if err := core.ValidateOwnModID(modID); err != nil {
		return 0, err
	}
	modsDir, err := activeModsDir(wotDir, activeVer)
	if err != nil {
		return 0, err
	}
	existing, err := ScanActiveMods(wotDir, activeVer)
	if err != nil {
		return 0, err
	}
	removed := 0
	for _, pkg := range existing {
		if strings.EqualFold(pkg.ID, modID) {
			if err := core.ValidatePathWithin(modsDir, pkg.FilePath); err != nil {
				return removed, err
			}
			if err := os.Remove(pkg.FilePath); err != nil && !os.IsNotExist(err) {
				return removed, err
			}
			removed++
		}
	}
	if deleteConfig && slug != "" {
		appDir, legacyDir := ResolveModConfigPaths(wotDir, slug)
		if appDir != "" {
			if appBase := filepath.Dir(appDir); filepath.Base(appBase) == "nosmall" {
				if err := core.ValidatePathWithin(appBase, appDir); err == nil {
					_ = os.RemoveAll(appDir)
				}
			}
		}
		if legacyDir != "" {
			if legacyBase := filepath.Join(wotDir, "mods", "configs", "nosmall"); true {
				if err := core.ValidatePathWithin(legacyBase, legacyDir); err == nil {
					_ = os.RemoveAll(legacyDir)
				}
			}
		}
	}
	return removed, nil
}

// UninstallMenu deletes only menu .wotmod files explicitly tracked as managed by this tool.
func (o *Ops) UninstallMenu(wotDir, activeVer string, state *storage.State) (int, error) {
	if err := o.ensureGameClosed(wotDir); err != nil {
		return 0, err
	}
	if state == nil || len(state.ManagedMenuFiles) == 0 {
		return 0, nil
	}
	modsDir, err := activeModsDir(wotDir, activeVer)
	if err != nil {
		return 0, err
	}
	removed := 0
	for name := range state.ManagedMenuFiles {
		if err := core.ValidateSafeFilename(name); err != nil {
			continue
		}
		target := filepath.Join(modsDir, name)
		if err := core.ValidatePathWithin(modsDir, target); err != nil {
			continue
		}
		if err := os.Remove(target); err == nil {
			removed++
		}
		delete(state.ManagedMenuFiles, name)
	}
	return removed, nil
}

// CleanupStaleFolders deletes only owned nosmall.* .wotmod files in older mods/<ver>/ dirs.
func (o *Ops) CleanupStaleFolders(wotDir, activeVer string) (int, error) {
	if err := o.ensureGameClosed(wotDir); err != nil {
		return 0, err
	}
	stale, err := ScanStaleFolders(wotDir, activeVer)
	if err != nil {
		return 0, err
	}
	removed := 0
	for _, folder := range stale {
		for _, name := range folder.Files {
			if err := core.ValidateSafeFilename(name); err != nil {
				continue
			}
			target := filepath.Join(folder.Path, name)
			if err := core.ValidatePathWithin(filepath.Join(wotDir, "mods"), target); err != nil {
				continue
			}
			if err := os.Remove(target); err == nil {
				removed++
			}
		}
	}
	return removed, nil
}

func extractZipEntry(f *zip.File, dst string, maxBytes int64) error {
	rc, err := f.Open()
	if err != nil {
		return err
	}
	defer rc.Close()
	out, err := os.OpenFile(dst, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0o644)
	if err != nil {
		return err
	}
	written, err := io.Copy(out, io.LimitReader(rc, maxBytes+1))
	closeErr := out.Close()
	if err != nil {
		_ = os.Remove(dst)
		return err
	}
	if closeErr != nil {
		_ = os.Remove(dst)
		return closeErr
	}
	if written > maxBytes {
		_ = os.Remove(dst)
		return errors.New("extracted file exceeds safety limit")
	}
	return nil
}

func copyFileAtomic(src, dst string) error {
	in, err := os.Open(src)
	if err != nil {
		return err
	}
	defer in.Close()

	dir := filepath.Dir(dst)
	tmp, err := os.CreateTemp(dir, ".wotmm-cp-*")
	if err != nil {
		return err
	}
	tmpPath := tmp.Name()
	cleanup := true
	defer func() {
		if cleanup {
			_ = os.Remove(tmpPath)
		}
	}()
	if _, err := io.Copy(tmp, in); err != nil {
		_ = tmp.Close()
		return err
	}
	if err := tmp.Close(); err != nil {
		return err
	}
	if err := os.Rename(tmpPath, dst); err != nil {
		return err
	}
	cleanup = false
	return nil
}
