package core

import (
	"fmt"
	"net/url"
	"path/filepath"
	"regexp"
	"strings"
)

var (
	allowedDownloadHosts = map[string]bool{
		"github.com":                         true,
		"objects.githubusercontent.com":      true,
		"release-assets.githubusercontent.com": true,
	}
	safeFilenameRe = regexp.MustCompile(`^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$`)
	sha256HexRe    = regexp.MustCompile(`^[0-9a-fA-F]{64}$`)
	wotVerRe       = regexp.MustCompile(`^\d+\.\d+\.\d+\.\d+$`)
)

// ValidateDownloadURL enforces HTTPS and the GitHub release host allowlist.
func ValidateDownloadURL(rawURL string) error {
	u, err := url.Parse(strings.TrimSpace(rawURL))
	if err != nil {
		return fmt.Errorf("invalid URL: %w", err)
	}
	if strings.ToLower(u.Scheme) != "https" {
		return fmt.Errorf("refusing non-HTTPS download URL scheme %q", u.Scheme)
	}
	host := strings.ToLower(u.Hostname())
	if !allowedDownloadHosts[host] {
		return fmt.Errorf("refusing untrusted download host %q", host)
	}
	if u.User != nil {
		return fmt.Errorf("refusing URL with embedded credentials")
	}
	return nil
}

// ValidateAPIURL allows HTTPS metadata requests strictly to api.github.com for nosmall/WoT_Mods.
func ValidateAPIURL(rawURL string) error {
	u, err := url.Parse(strings.TrimSpace(rawURL))
	if err != nil {
		return fmt.Errorf("invalid API URL: %w", err)
	}
	if strings.ToLower(u.Scheme) != "https" {
		return fmt.Errorf("refusing non-HTTPS API URL scheme %q", u.Scheme)
	}
	host := strings.ToLower(u.Hostname())
	if host != "api.github.com" {
		return fmt.Errorf("refusing untrusted API host %q", host)
	}
	if u.User != nil {
		return fmt.Errorf("refusing API URL with embedded credentials")
	}
	p := strings.ToLower(u.Path)
	if p != "/repos/nosmall/wot_mods" && !strings.HasPrefix(p, "/repos/nosmall/wot_mods/") {
		return fmt.Errorf("refusing unexpected API path %q", u.Path)
	}
	return nil
}

// ValidateBrowserURL allows opening only safe HTTPS GitHub links.
func ValidateBrowserURL(rawURL string) error {
	u, err := url.Parse(strings.TrimSpace(rawURL))
	if err != nil {
		return fmt.Errorf("invalid URL: %w", err)
	}
	if strings.ToLower(u.Scheme) != "https" {
		return fmt.Errorf("refusing non-HTTPS browser URL")
	}
	host := strings.ToLower(u.Hostname())
	if host != "github.com" {
		return fmt.Errorf("refusing external browser host %q", host)
	}
	if u.User != nil {
		return fmt.Errorf("refusing URL with embedded credentials")
	}
	p := strings.ToLower(u.Path)
	if !strings.HasPrefix(p, "/nosmall/wot_mods") &&
		!strings.HasPrefix(p, "/izeberg/modssettingsapi") &&
		!strings.HasPrefix(p, "/wot-public-mods/mods-list") {
		return fmt.Errorf("refusing unexpected GitHub path %q", u.Path)
	}
	return nil
}

// ValidateSafeFilename ensures name is a plain file name without path separators.
func ValidateSafeFilename(name string) error {
	s := strings.TrimSpace(name)
	if s == "" || strings.Contains(s, "..") || strings.ContainsAny(s, `/\`) {
		return fmt.Errorf("unsafe filename %q", name)
	}
	if !safeFilenameRe.MatchString(s) {
		return fmt.Errorf("invalid characters in filename %q", name)
	}
	return nil
}

// ValidateSHA256Hex validates a 64-character hexadecimal SHA-256 string.
func ValidateSHA256Hex(digest string) error {
	if !sha256HexRe.MatchString(strings.TrimSpace(digest)) {
		return fmt.Errorf("invalid SHA-256 digest %q", digest)
	}
	return nil
}

// ValidatePathWithin verifies that targetPath resolves strictly inside baseDir.
func ValidatePathWithin(baseDir, targetPath string) error {
	absBase, err := filepath.Abs(baseDir)
	if err != nil {
		return fmt.Errorf("resolve base dir: %w", err)
	}
	absTarget, err := filepath.Abs(targetPath)
	if err != nil {
		return fmt.Errorf("resolve target path: %w", err)
	}
	rel, err := filepath.Rel(absBase, absTarget)
	if err != nil {
		return fmt.Errorf("compute relative path: %w", err)
	}
	if rel == "." || rel == ".." || strings.HasPrefix(rel, ".."+string(filepath.Separator)) {
		return fmt.Errorf("path %q escapes base directory %q", targetPath, baseDir)
	}
	return nil
}

// IsSafeVersionFolderName reports whether name looks like a WoT version folder (A.B.C.D).
func IsSafeVersionFolderName(name string) bool {
	return wotVerRe.MatchString(strings.TrimSpace(name))
}

// ValidateOwnModID ensures a mod ID belongs to the nosmall.* namespace.
func ValidateOwnModID(modID string) error {
	s := strings.TrimSpace(modID)
	if !strings.HasPrefix(s, "nosmall.") || strings.Contains(s, "..") || strings.ContainsAny(s, `/\`) {
		return fmt.Errorf("refusing non-owned mod ID %q", modID)
	}
	return nil
}
