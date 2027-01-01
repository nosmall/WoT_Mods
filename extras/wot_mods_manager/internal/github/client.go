package github

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"time"

	"wot-mods-manager/internal/core"
)

const (
	DefaultManifestURL  = "https://github.com/nosmall/WoT_Mods/releases/latest/download/manifest.json"
	DefaultLatestAPIURL = "https://api.github.com/repos/nosmall/WoT_Mods/releases/latest"
	MaxManifestBytes    = 2 * 1024 * 1024
	MaxArtifactBytes    = 35 * 1024 * 1024
	defaultTimeout      = 25 * time.Second
)

// Client fetches release manifest.json with ETag caching and downloads
// SHA-256 verified release artifacts strictly from GitHub hosts.
type Client struct {
	HTTPClient         *http.Client
	ManifestURL        string
	LatestAPIURL       string
	UserAgent          string
	AllowLocalTestHost bool // Only for unit tests using httptest.Server.
}

// FetchResult holds the result of a manifest fetch attempt.
type FetchResult struct {
	Manifest    *core.Manifest
	ETag        string
	NotModified bool
	Source      string // "manifest_cdn" | "github_api"
}

// NewClient creates a production GitHub client enforcing HTTPS host allowlists.
func NewClient(version string) *Client {
	ua := "Nosmall-WoT-Mods-Manager/" + strings.TrimSpace(version)
	c := &Client{
		ManifestURL:  DefaultManifestURL,
		LatestAPIURL: DefaultLatestAPIURL,
		UserAgent:    ua,
	}
	c.HTTPClient = &http.Client{
		Timeout: defaultTimeout,
		CheckRedirect: func(req *http.Request, via []*http.Request) error {
			if len(via) >= 6 {
				return errors.New("too many redirects")
			}
			return c.validateURL(req.URL.String())
		},
	}
	return c
}

func (c *Client) validateURL(rawURL string) error {
	if c.AllowLocalTestHost {
		return nil
	}
	return core.ValidateDownloadURL(rawURL)
}

func (c *Client) validateAPIURL(rawURL string) error {
	if c.AllowLocalTestHost {
		return nil
	}
	return core.ValidateAPIURL(rawURL)
}

func (c *Client) newAPIRequest(ctx context.Context, urlStr, accept, etag string) (*http.Request, error) {
	if err := c.validateAPIURL(urlStr); err != nil {
		return nil, err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, urlStr, nil)
	if err != nil {
		return nil, err
	}
	if c.UserAgent != "" {
		req.Header.Set("User-Agent", c.UserAgent)
	}
	if accept != "" {
		req.Header.Set("Accept", accept)
	}
	if etag != "" {
		req.Header.Set("If-None-Match", etag)
	}
	return req, nil
}

func (c *Client) newRequest(ctx context.Context, urlStr, accept, etag string) (*http.Request, error) {
	if err := c.validateURL(urlStr); err != nil {
		return nil, err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, urlStr, nil)
	if err != nil {
		return nil, err
	}
	if c.UserAgent != "" {
		req.Header.Set("User-Agent", c.UserAgent)
	}
	if accept != "" {
		req.Header.Set("Accept", accept)
	}
	if etag != "" {
		req.Header.Set("If-None-Match", etag)
	}
	return req, nil
}

// FetchManifest fetches manifest.json from the CDN download endpoint first
// (avoiding the 60 req/h REST API limit), falling back to the GitHub API.
func (c *Client) FetchManifest(ctx context.Context, prevETag string) (*FetchResult, error) {
	res, err := c.fetchManifestDirect(ctx, c.ManifestURL, prevETag, "manifest_cdn")
	if err == nil {
		return res, nil
	}
	apiRes, apiErr := c.fetchManifestViaAPI(ctx)
	if apiErr == nil {
		return apiRes, nil
	}
	return nil, fmt.Errorf("manifest fetch failed (%v); API fallback failed (%v)", err, apiErr)
}

func (c *Client) fetchManifestDirect(ctx context.Context, urlStr, prevETag, source string) (*FetchResult, error) {
	req, err := c.newRequest(ctx, urlStr, "application/json", prevETag)
	if err != nil {
		return nil, err
	}
	resp, err := c.HTTPClient.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	if resp.StatusCode == http.StatusNotModified {
		return &FetchResult{NotModified: true, ETag: prevETag, Source: source}, nil
	}
	if resp.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("HTTP %d from %s", resp.StatusCode, source)
	}
	body, err := io.ReadAll(io.LimitReader(resp.Body, MaxManifestBytes+1))
	if err != nil {
		return nil, err
	}
	if len(body) > MaxManifestBytes {
		return nil, errors.New("manifest exceeds size limit")
	}
	var m core.Manifest
	if err := json.Unmarshal(body, &m); err != nil {
		return nil, fmt.Errorf("invalid manifest JSON: %w", err)
	}
	if m.SchemaVersion < 1 {
		return nil, fmt.Errorf("unexpected manifest schema_version %d", m.SchemaVersion)
	}
	return &FetchResult{
		Manifest: &m,
		ETag:     strings.TrimSpace(resp.Header.Get("ETag")),
		Source:   source,
	}, nil
}

var (
	legacyModAssetRe = regexp.MustCompile(`^(nosmall\.([a-z0-9_]+))_(\d+\.\d+\.\d+)\.wotmod$`)
	wotVerInTagRe    = regexp.MustCompile(`(\d+\.\d+\.\d+\.\d+)`)
)

type apiRelease struct {
	TagName     string `json:"tag_name"`
	HTMLURL     string `json:"html_url"`
	PublishedAt string `json:"published_at"`
	Assets      []struct {
		Name               string `json:"name"`
		Size               int64  `json:"size"`
		BrowserDownloadURL string `json:"browser_download_url"`
	} `json:"assets"`
}

func (c *Client) fetchManifestViaAPI(ctx context.Context) (*FetchResult, error) {
	req, err := c.newAPIRequest(ctx, c.LatestAPIURL, "application/vnd.github+json", "")
	if err != nil {
		return nil, err
	}
	req.Header.Set("X-GitHub-Api-Version", "2022-11-28")
	resp, err := c.HTTPClient.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("GitHub API HTTP %d", resp.StatusCode)
	}
	body, err := io.ReadAll(io.LimitReader(resp.Body, MaxManifestBytes+1))
	if err != nil {
		return nil, err
	}
	var rel apiRelease
	if err := json.Unmarshal(body, &rel); err != nil {
		return nil, fmt.Errorf("invalid GitHub API JSON: %w", err)
	}
	var sumsURL string
	for _, asset := range rel.Assets {
		if asset.Name == "manifest.json" && asset.BrowserDownloadURL != "" {
			return c.fetchManifestDirect(ctx, asset.BrowserDownloadURL, "", "github_api")
		}
		if asset.Name == "SHA256SUMS.txt" && asset.BrowserDownloadURL != "" {
			sumsURL = asset.BrowserDownloadURL
		}
	}

	// Legacy fallback for older releases published before manifest.json existed.
	hashes := make(map[string]string)
	if sumsURL != "" {
		if parsed, err := c.fetchSHA256Sums(ctx, sumsURL); err == nil {
			hashes = parsed
		}
	}
	wotVer := ""
	if m := wotVerInTagRe.FindStringSubmatch(rel.TagName); len(m) == 2 {
		wotVer = m[1]
	}
	mods := make([]core.ManifestMod, 0)
	for _, asset := range rel.Assets {
		match := legacyModAssetRe.FindStringSubmatch(asset.Name)
		if len(match) != 4 || asset.BrowserDownloadURL == "" {
			continue
		}
		modID := match[1]
		slug := match[2]
		ver := match[3]
		mods = append(mods, core.ManifestMod{
			ID:                  modID,
			Slug:                slug,
			Name:                humanizeSlug(slug),
			Version:             ver,
			VerifiedWoTVersion:  wotVer,
			AssetName:           asset.Name,
			DownloadURL:         asset.BrowserDownloadURL,
			SHA256:              hashes[asset.Name],
			SizeBytes:           asset.Size,
			DocsURL:             "https://github.com/nosmall/WoT_Mods/blob/main/mods/" + slug + "/README.md",
			ConfigAppDataSub:    []string{"mods", "nosmall", slug},
			ConfigLegacyRelPath: "mods/configs/nosmall/" + slug,
		})
	}
	if len(mods) == 0 {
		return nil, fmt.Errorf("latest release %q does not contain manifest.json or nosmall .wotmod assets", rel.TagName)
	}
	return &FetchResult{
		Manifest: &core.Manifest{
			SchemaVersion:     1,
			MinManagerVersion: "1.0.0",
			ReleaseTag:        rel.TagName,
			PublishedAt:       rel.PublishedAt,
			WoTVersion:        wotVer,
			Repo:              "nosmall/WoT_Mods",
			ReleaseURL:        rel.HTMLURL,
			Mods:              mods,
		},
		Source: "github_api_legacy",
	}, nil
}

func (c *Client) fetchSHA256Sums(ctx context.Context, urlStr string) (map[string]string, error) {
	req, err := c.newRequest(ctx, urlStr, "text/plain", "")
	if err != nil {
		return nil, err
	}
	resp, err := c.HTTPClient.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("SHA256SUMS HTTP %d", resp.StatusCode)
	}
	body, err := io.ReadAll(io.LimitReader(resp.Body, 256*1024))
	if err != nil {
		return nil, err
	}
	out := make(map[string]string)
	for _, line := range strings.Split(string(body), "\n") {
		fields := strings.Fields(strings.TrimSpace(line))
		if len(fields) >= 2 && core.ValidateSHA256Hex(fields[0]) == nil {
			out[strings.TrimPrefix(fields[1], "*")] = strings.ToLower(fields[0])
		}
	}
	return out, nil
}

func humanizeSlug(slug string) string {
	parts := strings.Split(slug, "_")
	for i, p := range parts {
		if p != "" {
			parts[i] = strings.ToUpper(p[:1]) + p[1:]
		}
	}
	return strings.Join(parts, " ")
}

// DownloadVerified downloads urlStr into a temp file beside destPath, enforces
// maxBytes and SHA-256 verification, and atomically replaces destPath.
func (c *Client) DownloadVerified(ctx context.Context, urlStr, destPath, expectedSHA256 string, maxBytes int64) error {
	if maxBytes <= 0 {
		maxBytes = MaxArtifactBytes
	}
	expected := strings.ToLower(strings.TrimSpace(expectedSHA256))
	if err := core.ValidateSHA256Hex(expected); err != nil {
		return err
	}
	req, err := c.newRequest(ctx, urlStr, "application/octet-stream", "")
	if err != nil {
		return err
	}
	resp, err := c.HTTPClient.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		return fmt.Errorf("download failed: HTTP %d", resp.StatusCode)
	}

	destDir := filepath.Dir(destPath)
	if err := os.MkdirAll(destDir, 0o755); err != nil {
		return err
	}
	tmp, err := os.CreateTemp(destDir, ".wotmm-dl-*")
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

	hasher := sha256.New()
	limited := io.LimitReader(resp.Body, maxBytes+1)
	written, err := io.Copy(io.MultiWriter(tmp, hasher), limited)
	if err != nil {
		_ = tmp.Close()
		return fmt.Errorf("write download: %w", err)
	}
	if err := tmp.Close(); err != nil {
		return err
	}
	if written <= 0 || written > maxBytes {
		return fmt.Errorf("unexpected download size: %d bytes", written)
	}
	actual := hex.EncodeToString(hasher.Sum(nil))
	if !strings.EqualFold(actual, expected) {
		return fmt.Errorf("SHA-256 mismatch (got %s, want %s)", actual, expected)
	}
	if err := os.Rename(tmpPath, destPath); err != nil {
		return err
	}
	cleanup = false
	return nil
}
