package github

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"

	"wot-mods-manager/internal/core"
)

func TestFetchManifestETagAndFallback(t *testing.T) {
	sample := core.Manifest{
		SchemaVersion:     1,
		MinManagerVersion: "1.0.0",
		ReleaseTag:        "wot-2.4.2.2-r1",
		WoTVersion:        "2.4.2.2",
	}
	raw, _ := json.Marshal(sample)

	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/manifest.json":
			if r.Header.Get("If-None-Match") == `"v1"` {
				w.WriteHeader(http.StatusNotModified)
				return
			}
			w.Header().Set("ETag", `"v1"`)
			_, _ = w.Write(raw)
		default:
			http.NotFound(w, r)
		}
	}))
	defer srv.Close()

	client := NewClient("1.0.0")
	client.AllowLocalTestHost = true
	client.ManifestURL = srv.URL + "/manifest.json"
	client.LatestAPIURL = srv.URL + "/api"

	res, err := client.FetchManifest(context.Background(), "")
	if err != nil {
		t.Fatalf("FetchManifest failed: %v", err)
	}
	if res.NotModified || res.ETag != `"v1"` || res.Manifest.ReleaseTag != "wot-2.4.2.2-r1" {
		t.Fatalf("unexpected fetch result: %+v", res)
	}

	res304, err := client.FetchManifest(context.Background(), `"v1"`)
	if err != nil {
		t.Fatalf("FetchManifest 304 failed: %v", err)
	}
	if !res304.NotModified {
		t.Fatalf("expected NotModified=true, got %+v", res304)
	}
}

func TestFetchManifestAPIFallback(t *testing.T) {
	sample := core.Manifest{SchemaVersion: 1, ReleaseTag: "wot-2.4.2.2-r2"}
	raw, _ := json.Marshal(sample)

	var srvURL string
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/missing":
			http.NotFound(w, r)
		case "/api":
			resp := map[string]any{
				"tag_name": "wot-2.4.2.2-r2",
				"assets": []map[string]string{
					{"name": "manifest.json", "browser_download_url": srvURL + "/asset-manifest"},
				},
			}
			_ = json.NewEncoder(w).Encode(resp)
		case "/asset-manifest":
			_, _ = w.Write(raw)
		}
	}))
	defer srv.Close()
	srvURL = srv.URL

	client := NewClient("1.0.0")
	client.AllowLocalTestHost = true
	client.ManifestURL = srv.URL + "/missing"
	client.LatestAPIURL = srv.URL + "/api"

	res, err := client.FetchManifest(context.Background(), "")
	if err != nil {
		t.Fatalf("expected API fallback success, got: %v", err)
	}
	if res.Source != "github_api" || res.Manifest.ReleaseTag != "wot-2.4.2.2-r2" {
		t.Fatalf("unexpected fallback result: %+v", res)
	}
}

func TestDownloadVerifiedAndRejectBadHash(t *testing.T) {
	payload := []byte("hello verified wotmod")
	sum := sha256.Sum256(payload)
	hexSum := hex.EncodeToString(sum[:])

	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_, _ = w.Write(payload)
	}))
	defer srv.Close()

	client := NewClient("1.0.0")
	client.AllowLocalTestHost = true

	dest := filepath.Join(t.TempDir(), "mod.wotmod")
	if err := client.DownloadVerified(context.Background(), srv.URL+"/file", dest, hexSum, 1024); err != nil {
		t.Fatalf("DownloadVerified failed: %v", err)
	}
	got, _ := os.ReadFile(dest)
	if string(got) != string(payload) {
		t.Fatalf("content mismatch: %q", string(got))
	}

	badDest := filepath.Join(t.TempDir(), "bad.wotmod")
	badHash := "0000000000000000000000000000000000000000000000000000000000000000"
	if err := client.DownloadVerified(context.Background(), srv.URL+"/file", badDest, badHash, 1024); err == nil {
		t.Fatal("expected SHA-256 mismatch error")
	}
	if _, err := os.Stat(badDest); !os.IsNotExist(err) {
		t.Fatal("bad download must not remain on disk")
	}
}

func TestFetchManifestLegacyAPIFallback(t *testing.T) {
	var srvURL string
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/missing":
			http.NotFound(w, r)
		case "/api":
			_ = json.NewEncoder(w).Encode(map[string]any{
				"tag_name":     "wot-2.4.2.2-r1",
				"html_url":     "https://github.com/nosmall/WoT_Mods/releases/tag/wot-2.4.2.2-r1",
				"published_at": "2027-01-01T10:00:00Z",
				"assets": []map[string]any{
					{"name": "nosmall.auto_collector_0.4.0.wotmod", "size": 12345, "browser_download_url": srvURL + "/ac.wotmod"},
					{"name": "SHA256SUMS.txt", "size": 100, "browser_download_url": srvURL + "/sums.txt"},
				},
			})
		case "/sums.txt":
			_, _ = w.Write([]byte("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa  nosmall.auto_collector_0.4.0.wotmod\n"))
		}
	}))
	defer srv.Close()
	srvURL = srv.URL

	client := NewClient("1.0.0")
	client.AllowLocalTestHost = true
	client.ManifestURL = srv.URL + "/missing"
	client.LatestAPIURL = srv.URL + "/api"

	res, err := client.FetchManifest(context.Background(), "")
	if err != nil {
		t.Fatalf("expected legacy API fallback success, got: %v", err)
	}
	if res.Source != "github_api_legacy" || res.Manifest.WoTVersion != "2.4.2.2" || len(res.Manifest.Mods) != 1 {
		t.Fatalf("unexpected legacy manifest: %+v", res)
	}
	m := res.Manifest.Mods[0]
	if m.ID != "nosmall.auto_collector" || m.Name != "Auto Collector" || m.Version != "0.4.0" || len(m.SHA256) != 64 {
		t.Fatalf("unexpected legacy mod entry: %+v", m)
	}
}
