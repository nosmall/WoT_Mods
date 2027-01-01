package main

import (
	"archive/zip"
	"bytes"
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
	"wot-mods-manager/internal/storage"
	"wot-mods-manager/internal/wot"
)

func buildTestMod(t *testing.T, id, ver string) ([]byte, string) {
	t.Helper()
	var buf bytes.Buffer
	zw := zip.NewWriter(&buf)
	hdr := &zip.FileHeader{Name: "meta.xml", Method: zip.Store}
	w, err := zw.CreateHeader(hdr)
	if err != nil {
		t.Fatal(err)
	}
	_, _ = w.Write([]byte("<root><id>" + id + "</id><version>" + ver + "</version></root>"))
	_ = zw.Close()
	raw := buf.Bytes()
	sum := sha256.Sum256(raw)
	return raw, hex.EncodeToString(sum[:])
}

func TestServiceRefreshInstallAndUninstallFlow(t *testing.T) {
	dataDir := t.TempDir()
	wotDir := t.TempDir()
	_ = os.WriteFile(filepath.Join(wotDir, "WorldOfTanks.exe"), []byte("MZ"), 0o644)
	_ = os.WriteFile(filepath.Join(wotDir, "paths.xml"), []byte(`<root><Paths><Path>./mods/2.4.2.2</Path></Paths></root>`), 0o644)
	_ = os.MkdirAll(filepath.Join(wotDir, "mods", "2.4.2.2"), 0o755)

	modBytes, modHash := buildTestMod(t, "nosmall.auto_collector", "0.4.1")
	var srvURL string
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/manifest.json" {
			m := core.Manifest{
				SchemaVersion:     1,
				MinManagerVersion: "1.0.0",
				ReleaseTag:        "wot-2.4.2.2-r1",
				WoTVersion:        "2.4.2.2",
				ReleaseURL:        "https://github.com/nosmall/WoT_Mods/releases/tag/wot-2.4.2.2-r1",
				Mods: []core.ManifestMod{{
					ID:                 "nosmall.auto_collector",
					Slug:               "auto_collector",
					Name:               "Auto Collector",
					Version:            "0.4.1",
					VerifiedWoTVersion: "2.4.2.2",
					AssetName:          "nosmall.auto_collector_0.4.1.wotmod",
					DownloadURL:        srvURL + "/ac.wotmod",
					SHA256:             modHash,
				}},
			}
			_ = json.NewEncoder(w).Encode(m)
			return
		}
		_, _ = w.Write(modBytes)
	}))
	defer srv.Close()
	srvURL = srv.URL

	store, err := storage.Open(dataDir, false)
	if err != nil {
		t.Fatal(err)
	}
	svc := NewService(filepath.Join(dataDir, "WoT_Mods_Manager.exe"), "1.0.0", "", "", store)
	svc.Client.AllowLocalTestHost = true
	svc.Client.ManifestURL = srv.URL + "/manifest.json"
	svc.Client.LatestAPIURL = srv.URL + "/api"
	svc.Ops = &wot.Ops{IsRunningFn: func(string) (bool, []uint32, error) { return false, nil, nil }}
	svc.DetectFn = func() []core.DetectedInstall { return []core.DetectedInstall{{Path: wotDir, Source: "test", Version: "2.4.2.2"}} }
	svc.SystemLocaleFn = func() string { return "cs" }

	initRes := svc.Init(12)
	if initRes.Language != "cs" || len(initRes.DetectedWoTDirs) != 1 {
		t.Fatalf("unexpected init result: %+v", initRes)
	}

	snap := svc.Refresh(context.Background(), true)
	if !snap.Online || snap.MissingCount != 1 || snap.GameWoTVersion != "2.4.2.2" {
		t.Fatalf("unexpected snapshot before install: %+v", snap)
	}

	res := svc.InstallMod(context.Background(), "nosmall.auto_collector", false)
	if !res.OK {
		t.Fatalf("InstallMod failed: %+v", res)
	}

	snap2 := svc.Refresh(context.Background(), false)
	if snap2.MissingCount != 0 || snap2.UpdateCount != 0 || snap2.OwnedCount != 1 {
		t.Fatalf("unexpected snapshot after install: %+v", snap2)
	}

	un := svc.UninstallAll(false, false)
	if !un.OK || un.RemovedCount != 1 {
		t.Fatalf("UninstallAll failed: %+v", un)
	}
}

func TestServiceModConfigFlow(t *testing.T) {
	t.Setenv("APPDATA", t.TempDir())
	dataDir := t.TempDir()
	store, err := storage.Open(dataDir, false)
	if err != nil {
		t.Fatal(err)
	}
	store.State.CachedManifest = &core.Manifest{
		SchemaVersion: 1,
		Mods: []core.ManifestMod{{
			ID:   "nosmall.auto_collector",
			Slug: "auto_collector",
			Name: "Auto Collector",
			ConfigSchema: &core.ConfigSchema{
				SchemaVersion: 1,
				Sections: []core.ConfigSection{{
					ID: "general",
					Fields: []core.ConfigField{
						{Path: []string{"enabled"}, Type: "bool", Default: true},
					},
				}},
			},
		}},
	}
	svc := NewService(filepath.Join(dataDir, "Nosmall_WoT_Mods_Manager.exe"), "1.0.0", "", "", store)
	svc.Ops = &wot.Ops{IsRunningFn: func(string) (bool, []uint32, error) { return false, nil, nil }}

	got := svc.GetModConfig("nosmall.auto_collector")
	if !got.OK || got.Data == nil || got.Data.Values["enabled"] != true {
		t.Fatalf("GetModConfig unexpected: %+v", got)
	}
	if res := svc.SaveModConfig("nosmall.auto_collector", `{"enabled":false}`); !res.OK {
		t.Fatalf("SaveModConfig failed: %+v", res)
	}
	got2 := svc.GetModConfig("nosmall.auto_collector")
	if !got2.OK || got2.Data.Values["enabled"] != false {
		t.Fatalf("expected updated enabled=false, got %+v", got2)
	}
	if res := svc.ResetModConfig("nosmall.auto_collector"); !res.OK {
		t.Fatalf("ResetModConfig failed: %+v", res)
	}
	got3 := svc.GetModConfig("nosmall.auto_collector")
	if !got3.OK || got3.Data.Values["enabled"] != true {
		t.Fatalf("expected reset enabled=true, got %+v", got3)
	}
}
