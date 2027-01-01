package selfupdate

import (
	"archive/zip"
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"

	"wot-mods-manager/internal/core"
	"wot-mods-manager/internal/github"
)

func TestApplyUpdateAndCleanup(t *testing.T) {
	dir := t.TempDir()
	exe := filepath.Join(dir, "WoT_Mods_Manager.exe")
	oldBytes := []byte("MZ-OLD-BINARY")
	newBytes := []byte("MZ-NEW-BINARY-V2")
	if err := os.WriteFile(exe, oldBytes, 0o755); err != nil {
		t.Fatal(err)
	}

	sum := sha256.Sum256(newBytes)
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_, _ = w.Write(newBytes)
	}))
	defer srv.Close()

	client := github.NewClient("1.0.0")
	client.AllowLocalTestHost = true

	target := core.ManifestManager{
		Version:     "2.0.0",
		AssetName:   "WoT_Mods_Manager.exe",
		DownloadURL: srv.URL + "/exe",
		SHA256:      hex.EncodeToString(sum[:]),
	}
	if err := ApplyUpdate(context.Background(), client, exe, target); err != nil {
		t.Fatalf("ApplyUpdate failed: %v", err)
	}

	got, _ := os.ReadFile(exe)
	if string(got) != string(newBytes) {
		t.Fatalf("expected replaced binary %q, got %q", newBytes, got)
	}
	gotOld, _ := os.ReadFile(exe + ".old")
	if string(gotOld) != string(oldBytes) {
		t.Fatalf("expected backup binary %q, got %q", oldBytes, gotOld)
	}

	CleanupOldBinary(exe)
	if _, err := os.Stat(exe + ".old"); !os.IsNotExist(err) {
		t.Fatal("expected .old binary to be removed by CleanupOldBinary")
	}
}

func TestApplyUpdateRejectsNonPE(t *testing.T) {
	dir := t.TempDir()
	exe := filepath.Join(dir, "WoT_Mods_Manager.exe")
	if err := os.WriteFile(exe, []byte("MZ-ORIG"), 0o755); err != nil {
		t.Fatal(err)
	}
	badBytes := []byte("NOT-A-PE-BINARY")
	sum := sha256.Sum256(badBytes)

	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_, _ = w.Write(badBytes)
	}))
	defer srv.Close()

	client := github.NewClient("1.0.0")
	client.AllowLocalTestHost = true
	target := core.ManifestManager{
		Version:     "2.0.0",
		DownloadURL: srv.URL + "/bad",
		SHA256:      hex.EncodeToString(sum[:]),
	}
	if err := ApplyUpdate(context.Background(), client, exe, target); err == nil {
		t.Fatal("expected error for non-PE executable")
	}
	got, _ := os.ReadFile(exe)
	if string(got) != "MZ-ORIG" {
		t.Fatalf("original binary must remain untouched, got %q", got)
	}
}

func makeUpdateZIP(t *testing.T, innerPath string, exeBytes []byte) (zipBytes []byte, zipSHA, exeSHA string) {
	t.Helper()
	var buf bytes.Buffer
	zw := zip.NewWriter(&buf)
	w, err := zw.Create(innerPath)
	if err != nil {
		t.Fatal(err)
	}
	_, _ = w.Write(exeBytes)
	if err := zw.Close(); err != nil {
		t.Fatal(err)
	}
	zipBytes = buf.Bytes()
	zSum := sha256.Sum256(zipBytes)
	eSum := sha256.Sum256(exeBytes)
	return zipBytes, hex.EncodeToString(zSum[:]), hex.EncodeToString(eSum[:])
}

func TestApplyUpdateFromZIP(t *testing.T) {
	dir := t.TempDir()
	exe := filepath.Join(dir, "Nosmall_WoT_Mods_Manager.exe")
	if err := os.WriteFile(exe, []byte("MZ-OLD"), 0o755); err != nil {
		t.Fatal(err)
	}
	newExe := []byte("MZ-NEW-FROM-ZIP-V2")
	zipBytes, zipSHA, exeSHA := makeUpdateZIP(t, "Nosmall_WoT_Mods_Manager/Nosmall_WoT_Mods_Manager.exe", newExe)

	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_, _ = w.Write(zipBytes)
	}))
	defer srv.Close()

	client := github.NewClient("1.0.0")
	client.AllowLocalTestHost = true

	// Bad exe_sha256 must fail and leave original binary untouched.
	badTarget := core.ManifestManager{
		Version:     "1.1.0",
		AssetName:   "Nosmall_WoT_Mods_Manager.zip",
		ExeName:     "Nosmall_WoT_Mods_Manager.exe",
		DownloadURL: srv.URL + "/Nosmall_WoT_Mods_Manager.zip",
		SHA256:      zipSHA,
		ExeSHA256:   "0000000000000000000000000000000000000000000000000000000000000000",
	}
	if err := ApplyUpdate(context.Background(), client, exe, badTarget); err == nil {
		t.Fatal("expected error for inner exe SHA-256 mismatch")
	}
	if got, _ := os.ReadFile(exe); string(got) != "MZ-OLD" {
		t.Fatalf("original binary modified after failed ZIP update: %q", got)
	}

	// Valid ZIP update must atomically replace binary and clean up .update.zip.
	okTarget := badTarget
	okTarget.ExeSHA256 = exeSHA
	if err := ApplyUpdate(context.Background(), client, exe, okTarget); err != nil {
		t.Fatalf("ApplyUpdate ZIP failed: %v", err)
	}
	if got, _ := os.ReadFile(exe); string(got) != string(newExe) {
		t.Fatalf("expected replaced binary %q, got %q", newExe, got)
	}
	if _, err := os.Stat(exe + ".update.zip"); !os.IsNotExist(err) {
		t.Fatal("expected temporary .update.zip to be removed")
	}
	CleanupOldBinary(exe)
}
