package storage

import (
	"os"
	"path/filepath"
	"testing"

	"wot-mods-manager/internal/core"
)

func TestStoreRoundTrip(t *testing.T) {
	dir := t.TempDir()
	s, err := Open(dir, false)
	if err != nil {
		t.Fatalf("Open failed: %v", err)
	}
	if s.Config.Language != "auto" {
		t.Fatalf("expected default auto language, got %q", s.Config.Language)
	}
	s.Config.WoTDir = `C:\Games\WoT_Test`
	s.Config.Language = "cs"
	s.State.ManifestETag = `"etag-123"`
	s.State.ManagedMenuFiles["izeberg.modssettingsapi_1.0.0.wotmod"] = core.ManagedMenuRecord{
		Filename: "izeberg.modssettingsapi_1.0.0.wotmod",
		SHA256:   "abc",
	}
	if err := s.SaveConfig(); err != nil {
		t.Fatalf("SaveConfig failed: %v", err)
	}
	if err := s.SaveState(); err != nil {
		t.Fatalf("SaveState failed: %v", err)
	}

	s2, err := Open(dir, false)
	if err != nil {
		t.Fatalf("re-Open failed: %v", err)
	}
	if s2.Config.WoTDir != `C:\Games\WoT_Test` || s2.Config.Language != "cs" {
		t.Fatalf("config mismatch: %+v", s2.Config)
	}
	if s2.State.ManifestETag != `"etag-123"` || len(s2.State.ManagedMenuFiles) != 1 {
		t.Fatalf("state mismatch: %+v", s2.State)
	}
}

func TestStoreHandlesCorruptJSON(t *testing.T) {
	dir := t.TempDir()
	if err := os.WriteFile(filepath.Join(dir, "config.json"), []byte("{not json"), 0o644); err != nil {
		t.Fatal(err)
	}
	s, err := Open(dir, false)
	if err != nil {
		t.Fatalf("expected graceful fallback on corrupt config, got: %v", err)
	}
	if s.Config.Language != "auto" {
		t.Fatalf("expected auto language after corrupt config, got %q", s.Config.Language)
	}
}

func TestResolveDataDirPortable(t *testing.T) {
	dir := t.TempDir()
	exe := filepath.Join(dir, "WoT_Mods_Manager.exe")
	got, fallback := ResolveDataDir(exe, filepath.Join(dir, "localapp"))
	if fallback || got != dir {
		t.Fatalf("expected portable dir %q (fallback=false), got %q (fallback=%v)", dir, got, fallback)
	}
}
