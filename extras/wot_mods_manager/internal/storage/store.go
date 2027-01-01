package storage

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"sync"

	"wot-mods-manager/internal/core"
)

const (
	appDataDirName = "NosmallWoTModsManager"
	configFileName = "config.json"
	stateFileName  = "state.json"
)

// Config holds user-editable portable preferences.
type Config struct {
	WoTDir                string `json:"wot_dir"`
	Language              string `json:"language"` // "auto" | "cs" | "en"
	SkippedManagerVersion string `json:"skipped_manager_version,omitempty"`
}

// State holds runtime cache and menu ownership tracking.
type State struct {
	ManifestETag     string                            `json:"manifest_etag,omitempty"`
	CachedManifest   *core.Manifest                    `json:"cached_manifest,omitempty"`
	LastCheckedUTC   string                            `json:"last_checked_utc,omitempty"`
	ManagedMenuFiles map[string]core.ManagedMenuRecord `json:"managed_menu_files,omitempty"`
}

// Store reads and atomically writes config.json and state.json.
// By default it uses the directory next to the executable (portable mode) and
// falls back to %LOCALAPPDATA%\WoTModsManager if that directory is read-only.
type Store struct {
	mu               sync.Mutex
	DataDir          string
	PortableFallback bool
	Config           Config
	State            State
}

// ResolveDataDir picks the portable directory next to exePath, or falls back
// to localAppData/WoTModsManager when the portable directory is not writable.
func ResolveDataDir(exePath, localAppData string) (dir string, fallback bool) {
	exeDir := filepath.Dir(exePath)
	if exeDir != "" && exeDir != "." && IsDirWritable(exeDir) {
		return exeDir, false
	}
	if localAppData != "" {
		return filepath.Join(localAppData, appDataDirName), true
	}
	if tmp := os.TempDir(); tmp != "" {
		return filepath.Join(tmp, appDataDirName), true
	}
	return exeDir, false
}

// IsDirWritable probes dir by creating and removing a temporary marker file.
func IsDirWritable(dir string) bool {
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return false
	}
	f, err := os.CreateTemp(dir, ".wotmm-write-test-*")
	if err != nil {
		return false
	}
	name := f.Name()
	_ = f.Close()
	_ = os.Remove(name)
	return true
}

// Open initializes a Store for dataDir and loads existing JSON files if present.
func Open(dataDir string, fallback bool) (*Store, error) {
	if err := os.MkdirAll(dataDir, 0o755); err != nil {
		return nil, fmt.Errorf("create data dir %q: %w", dataDir, err)
	}
	s := &Store{
		DataDir:          dataDir,
		PortableFallback: fallback,
		Config: Config{
			Language: "auto",
		},
		State: State{
			ManagedMenuFiles: make(map[string]core.ManagedMenuRecord),
		},
	}
	if err := s.loadJSON(filepath.Join(dataDir, configFileName), &s.Config); err != nil {
		return nil, err
	}
	if s.Config.Language != "cs" && s.Config.Language != "en" {
		s.Config.Language = "auto"
	}
	if err := s.loadJSON(filepath.Join(dataDir, stateFileName), &s.State); err != nil {
		return nil, err
	}
	if s.State.ManagedMenuFiles == nil {
		s.State.ManagedMenuFiles = make(map[string]core.ManagedMenuRecord)
	}
	return s, nil
}

// SaveConfig atomically writes config.json.
func (s *Store) SaveConfig() error {
	s.mu.Lock()
	defer s.mu.Unlock()
	return writeAtomicJSON(filepath.Join(s.DataDir, configFileName), s.Config)
}

// SaveState atomically writes state.json.
func (s *Store) SaveState() error {
	s.mu.Lock()
	defer s.mu.Unlock()
	return writeAtomicJSON(filepath.Join(s.DataDir, stateFileName), s.State)
}

func (s *Store) loadJSON(path string, dst any) error {
	raw, err := os.ReadFile(path)
	if err != nil {
		if os.IsNotExist(err) {
			return nil
		}
		return fmt.Errorf("read %q: %w", path, err)
	}
	if len(raw) == 0 {
		return nil
	}
	if err := json.Unmarshal(raw, dst); err != nil {
		// Corrupted local cache/config should not crash startup permanently.
		return nil
	}
	return nil
}

func writeAtomicJSON(targetPath string, value any) error {
	data, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		return err
	}
	data = append(data, '\n')
	dir := filepath.Dir(targetPath)
	tmp, err := os.CreateTemp(dir, ".wotmm-tmp-*")
	if err != nil {
		return err
	}
	tmpName := tmp.Name()
	cleanup := true
	defer func() {
		if cleanup {
			_ = os.Remove(tmpName)
		}
	}()
	if _, err := tmp.Write(data); err != nil {
		_ = tmp.Close()
		return err
	}
	if err := tmp.Close(); err != nil {
		return err
	}
	if err := os.Rename(tmpName, targetPath); err != nil {
		return err
	}
	cleanup = false
	return nil
}
