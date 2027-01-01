package selfupdate

import (
	"archive/zip"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"os"
	"path"
	"path/filepath"
	"strings"
	"time"

	"wot-mods-manager/internal/core"
	"wot-mods-manager/internal/github"
)

const MaxManagerBinaryBytes = 50 * 1024 * 1024

// CleanupOldBinary removes leftover .old, .new, and .update.zip files beside exePath.
func CleanupOldBinary(exePath string) {
	if exePath == "" {
		return
	}
	oldPath := exePath + ".old"
	for attempt := 0; attempt < 5; attempt++ {
		if _, err := os.Stat(oldPath); os.IsNotExist(err) {
			break
		}
		if err := os.Remove(oldPath); err == nil {
			break
		}
		time.Sleep(150 * time.Millisecond)
	}
	for _, suffix := range []string{".new", ".update.zip"} {
		p := exePath + suffix
		if _, err := os.Stat(p); err == nil {
			_ = os.Remove(p)
		}
	}
}

// CanSelfUpdate checks whether the directory holding exePath is writable.
func CanSelfUpdate(exePath string) bool {
	if exePath == "" {
		return false
	}
	dir := filepath.Dir(exePath)
	if dir == "" || dir == "." {
		return false
	}
	f, err := os.CreateTemp(dir, ".wotmm-upd-test-*")
	if err != nil {
		return false
	}
	name := f.Name()
	_ = f.Close()
	_ = os.Remove(name)
	return true
}

// VerifyPEHeader checks that path begins with the Windows PE signature ("MZ").
func VerifyPEHeader(path string) error {
	f, err := os.Open(path)
	if err != nil {
		return err
	}
	defer f.Close()
	var magic [2]byte
	n, err := f.Read(magic[:])
	if err != nil || n < 2 {
		return errors.New("downloaded binary is too small or unreadable")
	}
	if magic[0] != 'M' || magic[1] != 'Z' {
		return errors.New("downloaded file is not a valid Windows PE executable (missing MZ)")
	}
	return nil
}

func isZipTarget(target core.ManifestManager) bool {
	return strings.HasSuffix(strings.ToLower(strings.TrimSpace(target.AssetName)), ".zip") ||
		strings.HasSuffix(strings.ToLower(strings.TrimSpace(target.DownloadURL)), ".zip")
}

func extractVerifiedExeFromZIP(zipPath, dstPath, wantedName, expectedExeSHA string) error {
	zr, err := zip.OpenReader(zipPath)
	if err != nil {
		return fmt.Errorf("open update ZIP: %w", err)
	}
	defer zr.Close()

	var match *zip.File
	for _, f := range zr.File {
		if f.FileInfo().IsDir() {
			continue
		}
		if strings.EqualFold(path.Base(f.Name), wantedName) {
			match = f
			break
		}
	}
	if match == nil {
		return fmt.Errorf("update ZIP does not contain %q", wantedName)
	}

	rc, err := match.Open()
	if err != nil {
		return fmt.Errorf("read %q from update ZIP: %w", wantedName, err)
	}
	defer rc.Close()

	out, err := os.OpenFile(dstPath, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0o755)
	if err != nil {
		return err
	}
	hasher := sha256.New()
	written, copyErr := io.Copy(io.MultiWriter(out, hasher), io.LimitReader(rc, MaxManagerBinaryBytes+1))
	closeErr := out.Close()
	if copyErr != nil {
		_ = os.Remove(dstPath)
		return fmt.Errorf("extract %q: %w", wantedName, copyErr)
	}
	if closeErr != nil {
		_ = os.Remove(dstPath)
		return closeErr
	}
	if written <= 0 || written > MaxManagerBinaryBytes {
		_ = os.Remove(dstPath)
		return fmt.Errorf("unexpected extracted executable size: %d bytes", written)
	}

	if exp := strings.ToLower(strings.TrimSpace(expectedExeSHA)); exp != "" {
		if err := core.ValidateSHA256Hex(exp); err != nil {
			_ = os.Remove(dstPath)
			return err
		}
		actual := hex.EncodeToString(hasher.Sum(nil))
		if !strings.EqualFold(actual, exp) {
			_ = os.Remove(dstPath)
			return fmt.Errorf("extracted executable SHA-256 mismatch (got %s, want %s)", actual, exp)
		}
	}
	return nil
}

// ApplyUpdate downloads the target release asset (.zip or direct .exe), verifies
// SHA-256 (ZIP and inner executable when available) and PE header, then swaps it
// into place using the atomic rename-trick with automatic rollback on failure.
func ApplyUpdate(ctx context.Context, client *github.Client, exePath string, target core.ManifestManager) error {
	if exePath == "" {
		return errors.New("missing executable path")
	}
	if !CanSelfUpdate(exePath) {
		return errors.New("executable directory is not writable")
	}
	if err := core.ValidateSHA256Hex(target.SHA256); err != nil {
		return err
	}
	newPath := exePath + ".new"
	oldPath := exePath + ".old"
	_ = os.Remove(newPath)

	if isZipTarget(target) {
		zipPath := exePath + ".update.zip"
		_ = os.Remove(zipPath)
		defer os.Remove(zipPath)

		if err := client.DownloadVerified(ctx, target.DownloadURL, zipPath, target.SHA256, MaxManagerBinaryBytes); err != nil {
			return fmt.Errorf("download manager update ZIP: %w", err)
		}
		wantedExe := strings.TrimSpace(target.ExeName)
		if wantedExe == "" {
			wantedExe = filepath.Base(exePath)
		}
		if err := extractVerifiedExeFromZIP(zipPath, newPath, wantedExe, target.ExeSHA256); err != nil {
			_ = os.Remove(newPath)
			return err
		}
	} else {
		if err := client.DownloadVerified(ctx, target.DownloadURL, newPath, target.SHA256, MaxManagerBinaryBytes); err != nil {
			_ = os.Remove(newPath)
			return fmt.Errorf("download manager update: %w", err)
		}
	}

	if err := VerifyPEHeader(newPath); err != nil {
		_ = os.Remove(newPath)
		return err
	}

	_ = os.Remove(oldPath)
	if err := os.Rename(exePath, oldPath); err != nil {
		_ = os.Remove(newPath)
		return fmt.Errorf("rename current executable: %w", err)
	}
	if err := os.Rename(newPath, exePath); err != nil {
		// Roll back to previous working executable.
		_ = os.Rename(oldPath, exePath)
		_ = os.Remove(newPath)
		return fmt.Errorf("activate new executable (rolled back): %w", err)
	}
	return nil
}
