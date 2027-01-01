package wot

import (
	"archive/zip"
	"bytes"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"testing"

	"wot-mods-manager/internal/core"
)

func floatPtr(v float64) *float64 { return &v }

func TestLoadSaveResetModConfig(t *testing.T) {
	fakeAppData := t.TempDir()
	t.Setenv("APPDATA", fakeAppData)
	wotDir := t.TempDir()

	// Seed legacy config with _comments and an unknown custom key.
	legacyDir := filepath.Join(wotDir, "mods", "configs", "nosmall", "demo")
	if err := os.MkdirAll(legacyDir, 0o755); err != nil {
		t.Fatal(err)
	}
	legacyJSON := `{"_comments":{"enabled":"desc"},"enabled":false,"custom_keep":42,"hotkey":{"combo":"F8"}}`
	if err := os.WriteFile(filepath.Join(legacyDir, "config.json"), []byte(legacyJSON), 0o644); err != nil {
		t.Fatal(err)
	}

	schema := &core.ConfigSchema{
		SchemaVersion: 1,
		Sections: []core.ConfigSection{{
			ID: "general",
			Fields: []core.ConfigField{
				{Path: []string{"enabled"}, Type: "bool", Default: true},
				{Path: []string{"delay"}, Type: "number", Default: 1.5, Min: floatPtr(0.5), Max: floatPtr(5.0)},
				{Path: []string{"mode"}, Type: "select", Default: "auto", Options: []core.ConfigOption{{Value: "auto"}, {Value: "off"}}},
				{Path: []string{"hotkey", "combo"}, Type: "hotkey", Default: "ALT+Q"},
			},
		}},
	}

	loaded, err := LoadModConfig(wotDir, "nosmall.demo", "demo", "Demo", schema, "manifest", false)
	if err != nil {
		t.Fatalf("LoadModConfig failed: %v", err)
	}
	if !loaded.MigratedFromLegacy || loaded.SchemaSource != "manifest" {
		t.Fatalf("unexpected load metadata: %+v", loaded)
	}
	if loaded.Values["enabled"] != false || loaded.Values["delay"] != 1.5 || loaded.Values["hotkey.combo"] != "F8" {
		t.Fatalf("unexpected loaded values: %+v", loaded.Values)
	}

	// Blocked while game is running.
	if _, err := SaveModConfig(wotDir, "demo", schema, map[string]any{"enabled": true}, true); !errors.Is(err, ErrGameRunning) {
		t.Fatalf("expected ErrGameRunning, got %v", err)
	}

	// Out-of-range value rejected.
	if _, err := SaveModConfig(wotDir, "demo", schema, map[string]any{"delay": 99.0}, false); err == nil {
		t.Fatal("expected out-of-range delay error")
	}

	// Valid save preserves _comments and custom_keep.
	savedPath, err := SaveModConfig(wotDir, "demo", schema, map[string]any{
		"enabled":      true,
		"delay":        2.5,
		"mode":         "off",
		"hotkey.combo": "ctrl+alt+r",
	}, false)
	if err != nil {
		t.Fatalf("SaveModConfig failed: %v", err)
	}
	raw, _ := os.ReadFile(savedPath)
	var saved map[string]any
	if err := json.Unmarshal(raw, &saved); err != nil {
		t.Fatal(err)
	}
	if saved["enabled"] != true || saved["custom_keep"] != float64(42) || saved["_comments"] == nil {
		t.Fatalf("expected preserved metadata, got %+v", saved)
	}
	if hk := saved["hotkey"].(map[string]any); hk["combo"] != "CTRL+ALT+R" {
		t.Fatalf("expected normalized uppercase hotkey, got %+v", hk)
	}

	// Reset restores defaults while keeping _comments.
	if _, err := ResetModConfig(wotDir, "demo", schema, false); err != nil {
		t.Fatalf("ResetModConfig failed: %v", err)
	}
	reloaded, _ := LoadModConfig(wotDir, "nosmall.demo", "demo", "Demo", schema, "manifest", false)
	if reloaded.Values["mode"] != "auto" || reloaded.Values["hotkey.combo"] != "ALT+Q" {
		t.Fatalf("expected defaults after reset, got %+v", reloaded.Values)
	}
}

func TestLoadModConfigInferredSchema(t *testing.T) {
	fakeAppData := t.TempDir()
	t.Setenv("APPDATA", fakeAppData)
	cfgDir := filepath.Join(fakeAppData, "Wargaming.net", "WorldOfTanks", "mods", "nosmall", "localmod")
	_ = os.MkdirAll(cfgDir, 0o755)
	_ = os.WriteFile(filepath.Join(cfgDir, "config.json"), []byte(`{"_comments":{"enabled":"Main switch"},"enabled":true,"sub":{"val":3}}`), 0o644)

	payload, err := LoadModConfig(t.TempDir(), "nosmall.localmod", "localmod", "Local", nil, "", false)
	if err != nil {
		t.Fatalf("LoadModConfig inferred failed: %v", err)
	}
	if payload.SchemaSource != "inferred" || len(payload.Schema.Sections) != 2 {
		t.Fatalf("unexpected inferred payload: %+v", payload)
	}
}

func TestCleanInstallPreConfigureFromWotModSchema(t *testing.T) {
	fakeAppData := t.TempDir()
	t.Setenv("APPDATA", fakeAppData)
	wotDir := makeFakeWoTDir(t, "2.4.2.2")
	activeDir := filepath.Join(wotDir, "mods", "2.4.2.2")

	// Build a fake .wotmod carrying meta.xml and config_schema.json.
	var buf bytes.Buffer
	zw := zip.NewWriter(&buf)
	hw, _ := zw.CreateHeader(&zip.FileHeader{Name: "meta.xml", Method: zip.Store})
	_, _ = hw.Write([]byte(`<root><id>nosmall.demo</id><version>1.0.0</version></root>`))
	sw, _ := zw.CreateHeader(&zip.FileHeader{Name: "config_schema.json", Method: zip.Store})
	_, _ = sw.Write([]byte(`{
		"schema_version": 1,
		"sections": [{
			"id": "general",
			"title_cs": "Obecne",
			"title_en": "General",
			"fields": [
				{"path": ["enabled"], "type": "bool", "default": true},
				{"path": ["language"], "type": "select", "default": "auto", "options": [{"value":"auto"},{"value":"cs"}]}
			]
		}]
	}`))
	_ = zw.Close()
	if err := os.WriteFile(filepath.Join(activeDir, "nosmall.demo_1.0.0.wotmod"), buf.Bytes(), 0o644); err != nil {
		t.Fatal(err)
	}

	embedded := FindInstalledModSchema(wotDir, "2.4.2.2", "nosmall.demo")
	if embedded == nil {
		t.Fatal("expected FindInstalledModSchema to return embedded schema")
	}

	// No config.json exists yet; LoadModConfig should pre-populate defaults.
	loaded, err := LoadModConfig(wotDir, "nosmall.demo", "demo", "Demo", embedded, "wotmod", false)
	if err != nil {
		t.Fatalf("LoadModConfig failed: %v", err)
	}
	if loaded.ExistsOnDisk || loaded.SchemaSource != "wotmod" {
		t.Fatalf("unexpected clean-install payload: %+v", loaded)
	}
	if loaded.Values["enabled"] != true || loaded.Values["language"] != "auto" {
		t.Fatalf("expected schema defaults, got %+v", loaded.Values)
	}

	// Saving just one modified key should create a complete config.json with defaults for the rest.
	savedPath, err := SaveModConfig(wotDir, "demo", embedded, map[string]any{"language": "cs"}, false)
	if err != nil {
		t.Fatalf("SaveModConfig failed: %v", err)
	}
	raw, err := os.ReadFile(savedPath)
	if err != nil {
		t.Fatal(err)
	}
	var saved map[string]any
	if err := json.Unmarshal(raw, &saved); err != nil {
		t.Fatal(err)
	}
	if saved["enabled"] != true || saved["language"] != "cs" {
		t.Fatalf("expected complete pre-created config, got %+v", saved)
	}
}
