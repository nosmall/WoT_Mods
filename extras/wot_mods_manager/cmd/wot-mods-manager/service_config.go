package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"

	"wot-mods-manager/internal/core"
	"wot-mods-manager/internal/wot"
)

// ModConfigResult wraps LoadModConfig responses for IPC.
type ModConfigResult struct {
	OK    bool                   `json:"ok"`
	Error string                 `json:"error,omitempty"`
	Data  *core.ModConfigPayload `json:"data,omitempty"`
}

func (s *Service) resolveModMetaLocked(modID string) (slug, name string, schema *core.ConfigSchema, schemaSource string, err error) {
	if err := core.ValidateOwnModID(modID); err != nil {
		return "", "", nil, "", err
	}
	slug = strings.TrimPrefix(strings.ToLower(modID), "nosmall.")
	name = slug
	if s.Store.State.CachedManifest != nil {
		for i := range s.Store.State.CachedManifest.Mods {
			m := &s.Store.State.CachedManifest.Mods[i]
			if strings.EqualFold(m.ID, modID) {
				if m.Slug != "" {
					slug = m.Slug
				}
				if m.Name != "" {
					name = m.Name
				}
				if m.ConfigSchema != nil && len(m.ConfigSchema.Sections) > 0 {
					schema = m.ConfigSchema
					schemaSource = "manifest"
				}
				break
			}
		}
	}
	if schema == nil {
		wotDir := strings.TrimSpace(s.Store.Config.WoTDir)
		if wotDir != "" {
			if activeVer, _, _, verErr := wot.ResolveActiveGameVersion(wotDir); verErr == nil {
				if embedded := wot.FindInstalledModSchema(wotDir, activeVer, modID); embedded != nil {
					schema = embedded
					schemaSource = "wotmod"
				}
			}
		}
	}
	return slug, name, schema, schemaSource, nil
}

func (s *Service) isGameRunningLocked(wotDir string) bool {
	if s.Ops.IsRunningFn == nil {
		return false
	}
	running, _, err := s.Ops.IsRunningFn(wotDir)
	return err == nil && running
}

// GetModConfig loads the editable config.json and schema for one owned mod.
func (s *Service) GetModConfig(modID string) ModConfigResult {
	s.mu.Lock()
	defer s.mu.Unlock()
	slug, name, schema, schemaSource, err := s.resolveModMetaLocked(modID)
	if err != nil {
		return ModConfigResult{OK: false, Error: err.Error()}
	}
	wotDir := strings.TrimSpace(s.Store.Config.WoTDir)
	running := s.isGameRunningLocked(wotDir)
	payload, err := wot.LoadModConfig(wotDir, modID, slug, name, schema, schemaSource, running)
	if err != nil {
		return ModConfigResult{OK: false, Error: err.Error()}
	}
	return ModConfigResult{OK: true, Data: &payload}
}

// SaveModConfig validates and persists updated settings JSON for one owned mod.
func (s *Service) SaveModConfig(modID, updatesJSON string) ActionResult {
	s.mu.Lock()
	defer s.mu.Unlock()
	slug, _, schema, _, err := s.resolveModMetaLocked(modID)
	if err != nil {
		return ActionResult{OK: false, Error: err.Error()}
	}
	var updates map[string]any
	if err := json.Unmarshal([]byte(updatesJSON), &updates); err != nil {
		return ActionResult{OK: false, Error: fmt.Sprintf("invalid settings payload: %v", err)}
	}
	wotDir := strings.TrimSpace(s.Store.Config.WoTDir)
	running := s.isGameRunningLocked(wotDir)
	if _, err := wot.SaveModConfig(wotDir, slug, schema, updates, running); err != nil {
		s.lastError = err.Error()
		return mapOpError(err)
	}
	s.lastError = ""
	return ActionResult{OK: true}
}

// ResetModConfig restores declared schema defaults for one owned mod.
func (s *Service) ResetModConfig(modID string) ActionResult {
	s.mu.Lock()
	defer s.mu.Unlock()
	slug, _, schema, _, err := s.resolveModMetaLocked(modID)
	if err != nil {
		return ActionResult{OK: false, Error: err.Error()}
	}
	wotDir := strings.TrimSpace(s.Store.Config.WoTDir)
	running := s.isGameRunningLocked(wotDir)
	if _, err := wot.ResetModConfig(wotDir, slug, schema, running); err != nil {
		s.lastError = err.Error()
		return mapOpError(err)
	}
	s.lastError = ""
	return ActionResult{OK: true}
}

// ModConfigFolder returns the nearest existing directory for a mod's config.json.
func (s *Service) ModConfigFolder(modID string) (string, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	slug, _, _, _, err := s.resolveModMetaLocked(modID)
	if err != nil {
		return "", err
	}
	appDir, legacyDir := wot.ResolveModConfigPaths(strings.TrimSpace(s.Store.Config.WoTDir), slug)
	candidates := []string{appDir, legacyDir}
	if appDir != "" {
		nosmallDir := filepath.Dir(appDir)
		modsDir := filepath.Dir(nosmallDir)
		wotAppDir := filepath.Dir(modsDir)
		candidates = append(candidates, nosmallDir, modsDir, wotAppDir)
	}
	candidates = append(candidates, os.Getenv("APPDATA"))
	for _, dir := range candidates {
		if fileDirExists(dir) {
			return dir, nil
		}
	}
	return "", errors.New("config directory not found")
}

func fileDirExists(dir string) bool {
	if dir == "" {
		return false
	}
	if _, err := filepath.Abs(dir); err != nil {
		return false
	}
	return wot.HasModConfigDir(dir)
}
