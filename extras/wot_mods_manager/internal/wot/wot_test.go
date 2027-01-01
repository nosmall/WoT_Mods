package wot

import (
	"archive/zip"
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"

	"wot-mods-manager/internal/core"
	"wot-mods-manager/internal/github"
	"wot-mods-manager/internal/storage"
)

func makeFakeWotMod(t *testing.T, id, version string) ([]byte, string) {
	t.Helper()
	var buf bytes.Buffer
	zw := zip.NewWriter(&buf)
	meta := fmt.Sprintf("<root><id>%s</id><version>%s</version><name>%s</name></root>", id, version, id)
	hdr := &zip.FileHeader{Name: "meta.xml", Method: zip.Store}
	w, err := zw.CreateHeader(hdr)
	if err != nil {
		t.Fatal(err)
	}
	_, _ = w.Write([]byte(meta))
	if err := zw.Close(); err != nil {
		t.Fatal(err)
	}
	raw := buf.Bytes()
	sum := sha256.Sum256(raw)
	return raw, hex.EncodeToString(sum[:])
}

func makeFakeWoTDir(t *testing.T, ver string) string {
	t.Helper()
	dir := t.TempDir()
	_ = os.WriteFile(filepath.Join(dir, "WorldOfTanks.exe"), []byte("MZ"), 0o644)
	paths := fmt.Sprintf(`<root><Paths><Path>./mods/%s</Path></Paths></root>`, ver)
	_ = os.WriteFile(filepath.Join(dir, "paths.xml"), []byte(paths), 0o644)
	vxml := fmt.Sprintf(`<version.xml><version>v.%s #123</version></version.xml>`, ver)
	_ = os.WriteFile(filepath.Join(dir, "version.xml"), []byte(vxml), 0o644)
	_ = os.MkdirAll(filepath.Join(dir, "mods", ver), 0o755)
	return dir
}

func TestValidateAndResolveActiveGameVersion(t *testing.T) {
	dir := makeFakeWoTDir(t, "2.4.2.2")
	if err := ValidateWotDir(dir); err != nil {
		t.Fatalf("ValidateWotDir failed: %v", err)
	}
	ver, modsDir, src, err := ResolveActiveGameVersion(dir)
	if err != nil {
		t.Fatalf("ResolveActiveGameVersion failed: %v", err)
	}
	if ver != "2.4.2.2" || src != "paths.xml" || modsDir != filepath.Join(dir, "mods", "2.4.2.2") {
		t.Fatalf("unexpected resolve result: ver=%q src=%q dir=%q", ver, src, modsDir)
	}
}

func TestInstallUpdateUninstallAndStaleCleanup(t *testing.T) {
	wotDir := makeFakeWoTDir(t, "2.4.2.2")
	activeDir := filepath.Join(wotDir, "mods", "2.4.2.2")
	staleDir := filepath.Join(wotDir, "mods", "2.4.1.0")
	_ = os.MkdirAll(staleDir, 0o755)

	oldBytes, _ := makeFakeWotMod(t, "nosmall.auto_collector", "0.4.0")
	newBytes, newHash := makeFakeWotMod(t, "nosmall.auto_collector", "0.4.1")
	foreignBytes, _ := makeFakeWotMod(t, "other.mod", "1.0.0")

	// Seed old + duplicate + foreign in active dir, and owned + foreign in stale dir.
	_ = os.WriteFile(filepath.Join(activeDir, "nosmall.auto_collector_0.4.0.wotmod"), oldBytes, 0o644)
	_ = os.WriteFile(filepath.Join(activeDir, "other.mod_1.0.0.wotmod"), foreignBytes, 0o644)
	_ = os.WriteFile(filepath.Join(staleDir, "nosmall.auto_collector_0.3.9.wotmod"), oldBytes, 0o644)
	_ = os.WriteFile(filepath.Join(staleDir, "other.mod_1.0.0.wotmod"), foreignBytes, 0o644)

	// Legacy config dir to test preserve vs delete.
	legacyCfg := filepath.Join(wotDir, "mods", "configs", "nosmall", "auto_collector")
	_ = os.MkdirAll(legacyCfg, 0o755)
	_ = os.WriteFile(filepath.Join(legacyCfg, "config.json"), []byte("{}"), 0o644)

	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_, _ = w.Write(newBytes)
	}))
	defer srv.Close()

	client := github.NewClient("1.0.0")
	client.AllowLocalTestHost = true

	ops := &Ops{IsRunningFn: func(string) (bool, []uint32, error) { return true, []uint32{42}, nil }}
	modSpec := core.ManifestMod{
		ID:          "nosmall.auto_collector",
		Slug:        "auto_collector",
		Name:        "Auto Collector",
		Version:     "0.4.1",
		AssetName:   "nosmall.auto_collector_0.4.1.wotmod",
		DownloadURL: srv.URL + "/mod",
		SHA256:      newHash,
	}

	// Blocked while game is running.
	if err := ops.InstallOrUpdateMod(context.Background(), client, wotDir, "2.4.2.2", modSpec); !errors.Is(err, ErrGameRunning) {
		t.Fatalf("expected ErrGameRunning, got %v", err)
	}

	// Allow operations now that game is closed.
	ops.IsRunningFn = func(string) (bool, []uint32, error) { return false, nil, nil }
	if err := ops.InstallOrUpdateMod(context.Background(), client, wotDir, "2.4.2.2", modSpec); err != nil {
		t.Fatalf("InstallOrUpdateMod failed: %v", err)
	}
	if fileExists(filepath.Join(activeDir, "nosmall.auto_collector_0.4.0.wotmod")) {
		t.Fatal("old version should have been deleted")
	}
	if !fileExists(filepath.Join(activeDir, "nosmall.auto_collector_0.4.1.wotmod")) {
		t.Fatal("new version should exist")
	}
	if !fileExists(filepath.Join(activeDir, "other.mod_1.0.0.wotmod")) {
		t.Fatal("foreign mod must never be touched")
	}

	// Stale cleanup deletes only owned mod in older folder.
	removedStale, err := ops.CleanupStaleFolders(wotDir, "2.4.2.2")
	if err != nil || removedStale != 1 {
		t.Fatalf("expected 1 stale removed, got %d (err=%v)", removedStale, err)
	}
	if !fileExists(filepath.Join(staleDir, "other.mod_1.0.0.wotmod")) {
		t.Fatal("foreign mod in stale folder must stay untouched")
	}

	// Uninstall keeping config.
	if _, err := ops.UninstallMod(wotDir, "2.4.2.2", modSpec.ID, modSpec.Slug, false); err != nil {
		t.Fatalf("UninstallMod (keep config) failed: %v", err)
	}
	if !dirExists(legacyCfg) {
		t.Fatal("config should be preserved when deleteConfig=false")
	}

	// Reinstall then uninstall with deleteConfig=true (uses isolated APPDATA).
	fakeAppData := t.TempDir()
	t.Setenv("APPDATA", fakeAppData)
	appCfg := filepath.Join(fakeAppData, "Wargaming.net", "WorldOfTanks", "mods", "nosmall", "auto_collector")
	_ = os.MkdirAll(appCfg, 0o755)
	_ = os.WriteFile(filepath.Join(appCfg, "config.json"), []byte("{}"), 0o644)

	if err := ops.InstallOrUpdateMod(context.Background(), client, wotDir, "2.4.2.2", modSpec); err != nil {
		t.Fatal(err)
	}
	if _, err := ops.UninstallMod(wotDir, "2.4.2.2", modSpec.ID, modSpec.Slug, true); err != nil {
		t.Fatal(err)
	}
	if dirExists(legacyCfg) || dirExists(appCfg) {
		t.Fatal("expected both legacy and APPDATA config dirs to be removed when deleteConfig=true")
	}
}

func TestMenuInstallAndProtectedUninstall(t *testing.T) {
	wotDir := makeFakeWoTDir(t, "2.4.2.2")
	activeDir := filepath.Join(wotDir, "mods", "2.4.2.2")

	msaBytes, msaHash := makeFakeWotMod(t, "izeberg.modssettingsapi", "1.7.0")
	mlaBytes, mlaHash := makeFakeWotMod(t, "me.poliroid.modslistapi", "1.6.0")

	var zipBuf bytes.Buffer
	zw := zip.NewWriter(&zipBuf)
	for name, data := range map[string][]byte{
		"izeberg.modssettingsapi_1.7.0.wotmod": msaBytes,
		"me.poliroid.modslistapi_1.6.0.wotmod": mlaBytes,
	} {
		w, _ := zw.Create(name)
		_, _ = w.Write(data)
	}
	_ = zw.Close()
	bundleBytes := zipBuf.Bytes()
	bundleSum := sha256.Sum256(bundleBytes)

	// Add an external file to verify UninstallMenu never touches it.
	extFile := filepath.Join(activeDir, "external.modpack.file.wotmod")
	_ = os.WriteFile(extFile, msaBytes, 0o644)

	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_, _ = w.Write(bundleBytes)
	}))
	defer srv.Close()

	client := github.NewClient("1.0.0")
	client.AllowLocalTestHost = true
	ops := &Ops{IsRunningFn: func(string) (bool, []uint32, error) { return false, nil, nil }}
	state := &storage.State{ManagedMenuFiles: make(map[string]core.ManagedMenuRecord)}

	bundle := core.ManifestMenuBundle{
		AssetName:   "menu_dependencies.zip",
		DownloadURL: srv.URL + "/menu.zip",
		SHA256:      hex.EncodeToString(bundleSum[:]),
		Packages: []core.ManifestMenuPackage{
			{Name: "MSA", Filename: "izeberg.modssettingsapi_1.7.0.wotmod", SHA256: msaHash},
			{Name: "MLA", Filename: "me.poliroid.modslistapi_1.6.0.wotmod", SHA256: mlaHash},
		},
	}

	if err := ops.InstallOrUpdateMenu(context.Background(), client, wotDir, "2.4.2.2", bundle, state); err != nil {
		t.Fatalf("InstallOrUpdateMenu failed: %v", err)
	}
	if len(state.ManagedMenuFiles) != 2 {
		t.Fatalf("expected 2 managed menu records, got %d", len(state.ManagedMenuFiles))
	}
	removed, err := ops.UninstallMenu(wotDir, "2.4.2.2", state)
	if err != nil || removed != 2 {
		t.Fatalf("expected 2 managed menu files removed, got %d (err=%v)", removed, err)
	}
	if !fileExists(extFile) {
		t.Fatal("external modpack file must not be deleted by UninstallMenu")
	}
}
