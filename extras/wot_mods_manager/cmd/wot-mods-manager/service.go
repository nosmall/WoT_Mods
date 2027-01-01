package main

import (
	"context"
	"errors"
	"fmt"
	"path/filepath"
	"strings"
	"sync"
	"time"

	"wot-mods-manager/internal/core"
	"wot-mods-manager/internal/github"
	"wot-mods-manager/internal/selfupdate"
	"wot-mods-manager/internal/storage"
	"wot-mods-manager/internal/wot"
)

// ActionResult is the uniform IPC reply for mutating actions.
type ActionResult struct {
	OK           bool   `json:"ok"`
	Code         string `json:"code,omitempty"` // "game_running" | "patch_mismatch" | "readonly_exe" | "busy"
	Error        string `json:"error,omitempty"`
	RemovedCount int    `json:"removed_count,omitempty"`
	ShouldQuit   bool   `json:"should_quit,omitempty"`
}

// InitPayload is returned on initial handshake with the embedded UI.
type InitPayload struct {
	GUIVersion      string                 `json:"gui_version"`
	Language        string                 `json:"language"`
	DetectedWoTDirs []core.DetectedInstall `json:"detected_wot_dirs"`
	BootMs          int64                  `json:"boot_ms"`
}

// Service coordinates portable storage, GitHub manifest client, WoT operations,
// and self-update while serializing mutations with a mutex.
type Service struct {
	mu             sync.Mutex
	GUIVersion     string
	GUICommit      string
	GUIBuildDate   string
	ExePath        string
	Store          *storage.Store
	Client         *github.Client
	Ops            *wot.Ops
	DetectFn       func() []core.DetectedInstall
	SystemLocaleFn func() string
	BeforeRelaunch func()

	lastSource    string
	lastError     string
	online        bool
	offlineReason string
}

// NewService wires a Service with production defaults.
func NewService(exePath, version, commit, buildDate string, store *storage.Store) *Service {
	return &Service{
		GUIVersion:     version,
		GUICommit:      commit,
		GUIBuildDate:   buildDate,
		ExePath:        exePath,
		Store:          store,
		Client:         github.NewClient(version),
		Ops:            wot.NewOps(),
		DetectFn:       wot.DetectInstallations,
		SystemLocaleFn: DetectWindowsLocale,
	}
}

// EffectiveLanguage resolves "auto" using the OS locale.
func (s *Service) EffectiveLanguage() string {
	lang := s.Store.Config.Language
	if lang == "cs" || lang == "en" {
		return lang
	}
	if s.SystemLocaleFn != nil {
		return s.SystemLocaleFn()
	}
	return "en"
}

// Init resolves initial language and auto-detects WoT installations.
func (s *Service) Init(bootMs int64) InitPayload {
	s.mu.Lock()
	defer s.mu.Unlock()
	detected := s.detect()
	if s.Store.Config.WoTDir == "" && len(detected) > 0 {
		s.Store.Config.WoTDir = detected[0].Path
		_ = s.Store.SaveConfig()
	}
	return InitPayload{
		GUIVersion:      s.GUIVersion,
		Language:        s.EffectiveLanguage(),
		DetectedWoTDirs: detected,
		BootMs:          bootMs,
	}
}

func (s *Service) detect() []core.DetectedInstall {
	if s.DetectFn == nil {
		return []core.DetectedInstall{}
	}
	found := s.DetectFn()
	if found == nil {
		return []core.DetectedInstall{}
	}
	return found
}

// CheckGameRunning performs a fast local check for WorldOfTanks.exe without network I/O.
func (s *Service) CheckGameRunning() bool {
	s.mu.Lock()
	wotDir := strings.TrimSpace(s.Store.Config.WoTDir)
	isRunningFn := s.Ops.IsRunningFn
	s.mu.Unlock()
	if isRunningFn == nil {
		return false
	}
	running, _, err := isRunningFn(wotDir)
	return err == nil && running
}

// Refresh builds a complete AppSnapshot, optionally fetching manifest.json from GitHub.
func (s *Service) Refresh(ctx context.Context, fetchOnline bool) core.AppSnapshot {
	s.mu.Lock()
	defer s.mu.Unlock()

	if fetchOnline {
		res, err := s.Client.FetchManifest(ctx, s.Store.State.ManifestETag)
		if err != nil {
			s.online = false
			s.offlineReason = err.Error()
			s.lastError = err.Error()
		} else {
			s.online = true
			s.offlineReason = ""
			s.lastSource = res.Source
			s.Store.State.LastCheckedUTC = time.Now().UTC().Format(time.RFC3339)
			if !res.NotModified && res.Manifest != nil {
				s.Store.State.CachedManifest = res.Manifest
				s.Store.State.ManifestETag = res.ETag
			}
			_ = s.Store.SaveState()
		}
	}

	return s.buildSnapshotLocked()
}

func (s *Service) buildSnapshotLocked() core.AppSnapshot {
	manifest := s.Store.State.CachedManifest
	detected := s.detect()
	wotDir := strings.TrimSpace(s.Store.Config.WoTDir)
	if wotDir == "" && len(detected) > 0 {
		wotDir = detected[0].Path
		s.Store.Config.WoTDir = wotDir
		_ = s.Store.SaveConfig()
	}

	snap := core.AppSnapshot{
		GUIVersion:      s.GUIVersion,
		Language:        s.EffectiveLanguage(),
		Online:          s.online,
		OfflineReason:   s.offlineReason,
		LastCheckedUTC:  s.Store.State.LastCheckedUTC,
		WoTDir:          wotDir,
		DetectedWoTDirs: detected,
		Mods:            []core.ModView{},
		StaleFolders:    []core.StaleFolder{},
		Diag: core.DiagInfo{
			GUIVersion:       s.GUIVersion,
			GUIBuildDate:     s.GUIBuildDate,
			GUICommit:        s.GUICommit,
			Author:           "nosmall",
			RepoURL:          "https://github.com/nosmall/WoT_Mods",
			ExePath:          s.ExePath,
			DataDir:          s.Store.DataDir,
			PortableFallback: s.Store.PortableFallback,
			ManifestSource:   s.lastSource,
			ManifestETag:     s.Store.State.ManifestETag,
			LastError:        s.lastError,
		},
	}

	if manifest != nil {
		snap.ReleaseTag = manifest.ReleaseTag
		snap.ReleaseURL = manifest.ReleaseURL
		snap.ReleaseWoTVer = manifest.WoTVersion
	}

	canSelf := selfupdate.CanSelfUpdate(s.ExePath)
	snap.ManagerUpdate = core.EvaluateManagerUpdate(s.GUIVersion, manifest, s.Store.Config.SkippedManagerVersion, canSelf)

	var activeInstalled []core.InstalledPkg
	if wotDir != "" {
		if err := wot.ValidateWotDir(wotDir); err != nil {
			snap.WoTDirError = err.Error()
		} else {
			snap.WoTDirValid = true
			ver, modsDir, src, err := wot.ResolveActiveGameVersion(wotDir)
			if err != nil {
				snap.WoTDirError = err.Error()
			} else {
				snap.GameWoTVersion = ver
				snap.Diag.WoTVersionSource = src
				snap.Diag.ActiveModsDir = modsDir
				if pkgs, scanErr := wot.ScanActiveMods(wotDir, ver); scanErr == nil {
					activeInstalled = pkgs
					snap.Diag.ActivePkgCount = len(pkgs)
				}
				if stale, staleErr := wot.ScanStaleFolders(wotDir, ver); staleErr == nil {
					snap.StaleFolders = stale
					for _, sf := range stale {
						snap.StaleFileCount += len(sf.Files)
					}
				}
			}
		}
		if s.Ops.IsRunningFn != nil {
			if running, _, err := s.Ops.IsRunningFn(wotDir); err == nil {
				snap.GameRunning = running
			}
		}
	}

	snap.PatchMismatch = core.IsWoTPatchMismatch(snap.GameWoTVersion, snap.ReleaseWoTVer)
	snap.Mods = core.ComputeModViews(manifest, activeInstalled, snap.GameWoTVersion, func(slug string) bool {
		return wot.HasModConfig(wotDir, slug)
	})
	for _, m := range snap.Mods {
		if m.Status == core.ModStatusUpdateAvailable || m.Status == core.ModStatusDuplicate {
			snap.UpdateCount++
		}
		if m.Status == core.ModStatusNotInstalled {
			snap.MissingCount++
		}
		if m.CanUninstall {
			snap.OwnedCount++
		}
	}
	snap.Menu = core.ComputeMenuView(manifest, activeInstalled, s.Store.State.ManagedMenuFiles)
	return snap
}

// SetLanguage updates the stored UI language preference ("auto" | "cs" | "en").
func (s *Service) SetLanguage(lang string) ActionResult {
	s.mu.Lock()
	defer s.mu.Unlock()
	if lang != "auto" && lang != "cs" && lang != "en" {
		return ActionResult{OK: false, Error: "unsupported language"}
	}
	s.Store.Config.Language = lang
	if err := s.Store.SaveConfig(); err != nil {
		return ActionResult{OK: false, Error: err.Error()}
	}
	return ActionResult{OK: true}
}

// SetWoTDir validates and persists the selected WoT installation directory.
func (s *Service) SetWoTDir(dir string) ActionResult {
	s.mu.Lock()
	defer s.mu.Unlock()
	clean := filepath.Clean(strings.TrimSpace(dir))
	if err := wot.ValidateWotDir(clean); err != nil {
		return ActionResult{OK: false, Error: err.Error()}
	}
	s.Store.Config.WoTDir = clean
	if err := s.Store.SaveConfig(); err != nil {
		return ActionResult{OK: false, Error: err.Error()}
	}
	return ActionResult{OK: true}
}

func (s *Service) activeContextLocked() (wotDir, activeVer string, manifest *core.Manifest, err error) {
	wotDir = strings.TrimSpace(s.Store.Config.WoTDir)
	if err := wot.ValidateWotDir(wotDir); err != nil {
		return "", "", nil, err
	}
	ver, _, _, err := wot.ResolveActiveGameVersion(wotDir)
	if err != nil {
		return "", "", nil, err
	}
	return wotDir, ver, s.Store.State.CachedManifest, nil
}

func mapOpError(err error) ActionResult {
	if errors.Is(err, wot.ErrGameRunning) {
		return ActionResult{OK: false, Code: "game_running", Error: err.Error()}
	}
	return ActionResult{OK: false, Error: err.Error()}
}

// InstallMod installs or updates one owned mod from the cached manifest.
func (s *Service) InstallMod(ctx context.Context, modID string, forceMismatch bool) ActionResult {
	s.mu.Lock()
	defer s.mu.Unlock()

	wotDir, activeVer, manifest, err := s.activeContextLocked()
	if err != nil {
		return ActionResult{OK: false, Error: err.Error()}
	}
	if manifest == nil {
		return ActionResult{OK: false, Error: "manifest not loaded yet"}
	}
	var target *core.ManifestMod
	for i := range manifest.Mods {
		if strings.EqualFold(manifest.Mods[i].ID, modID) {
			target = &manifest.Mods[i]
			break
		}
	}
	if target == nil {
		return ActionResult{OK: false, Error: fmt.Sprintf("mod %q not found in manifest", modID)}
	}
	if !forceMismatch && core.IsWoTPatchMismatch(activeVer, target.VerifiedWoTVersion) {
		return ActionResult{OK: false, Code: "patch_mismatch", Error: "WoT version mismatch"}
	}
	if err := s.Ops.InstallOrUpdateMod(ctx, s.Client, wotDir, activeVer, *target); err != nil {
		s.lastError = err.Error()
		return mapOpError(err)
	}
	s.lastError = ""
	return ActionResult{OK: true}
}

// InstallMenu installs or updates the optional in-game menu bundle.
func (s *Service) InstallMenu(ctx context.Context, forceMismatch bool) ActionResult {
	s.mu.Lock()
	defer s.mu.Unlock()

	wotDir, activeVer, manifest, err := s.activeContextLocked()
	if err != nil {
		return ActionResult{OK: false, Error: err.Error()}
	}
	if manifest == nil || manifest.MenuBundle == nil {
		return ActionResult{OK: false, Error: "menu bundle is not available in this release"}
	}
	if !forceMismatch && core.IsWoTPatchMismatch(activeVer, manifest.WoTVersion) {
		return ActionResult{OK: false, Code: "patch_mismatch", Error: "WoT version mismatch"}
	}
	if err := s.Ops.InstallOrUpdateMenu(ctx, s.Client, wotDir, activeVer, *manifest.MenuBundle, &s.Store.State); err != nil {
		s.lastError = err.Error()
		return mapOpError(err)
	}
	_ = s.Store.SaveState()
	s.lastError = ""
	return ActionResult{OK: true}
}

// UninstallMenu removes only menu .wotmod files tracked as managed by this tool.
func (s *Service) UninstallMenu() ActionResult {
	s.mu.Lock()
	defer s.mu.Unlock()

	wotDir, activeVer, _, err := s.activeContextLocked()
	if err != nil {
		return ActionResult{OK: false, Error: err.Error()}
	}
	removed, err := s.Ops.UninstallMenu(wotDir, activeVer, &s.Store.State)
	if err != nil {
		s.lastError = err.Error()
		return mapOpError(err)
	}
	_ = s.Store.SaveState()
	return ActionResult{OK: true, RemovedCount: removed}
}

// UpdateAll installs/updates all missing, outdated, or duplicate manifest mods (and optionally menu).
func (s *Service) UpdateAll(ctx context.Context, includeMenu, forceMismatch bool) ActionResult {
	s.mu.Lock()
	defer s.mu.Unlock()

	wotDir, activeVer, manifest, err := s.activeContextLocked()
	if err != nil {
		return ActionResult{OK: false, Error: err.Error()}
	}
	if manifest == nil {
		return ActionResult{OK: false, Error: "manifest not loaded yet"}
	}
	if !forceMismatch && core.IsWoTPatchMismatch(activeVer, manifest.WoTVersion) {
		return ActionResult{OK: false, Code: "patch_mismatch", Error: "WoT version mismatch"}
	}
	installed, _ := wot.ScanActiveMods(wotDir, activeVer)
	views := core.ComputeModViews(manifest, installed, activeVer, nil)
	byID := make(map[string]core.ManifestMod, len(manifest.Mods))
	for _, m := range manifest.Mods {
		byID[strings.ToLower(m.ID)] = m
	}

	// If no mod is installed yet, install all manifest mods; otherwise update outdated/duplicate/missing.
	count := 0
	for _, v := range views {
		if !v.CanInstall {
			continue
		}
		if v.Status == core.ModStatusUpToDate {
			continue
		}
		spec, ok := byID[strings.ToLower(v.ID)]
		if !ok {
			continue
		}
		if err := s.Ops.InstallOrUpdateMod(ctx, s.Client, wotDir, activeVer, spec); err != nil {
			s.lastError = err.Error()
			return mapOpError(err)
		}
		count++
	}
	if includeMenu && manifest.MenuBundle != nil {
		menuView := core.ComputeMenuView(manifest, installed, s.Store.State.ManagedMenuFiles)
		if menuView.CanInstall && menuView.Status != core.MenuStatusExternal {
			if err := s.Ops.InstallOrUpdateMenu(ctx, s.Client, wotDir, activeVer, *manifest.MenuBundle, &s.Store.State); err != nil {
				s.lastError = err.Error()
				return mapOpError(err)
			}
			_ = s.Store.SaveState()
			count++
		}
	}
	s.lastError = ""
	return ActionResult{OK: true, RemovedCount: count}
}

// UninstallMod removes one owned mod and optionally its %APPDATA% + legacy configs.
func (s *Service) UninstallMod(modID string, deleteConfig bool) ActionResult {
	s.mu.Lock()
	defer s.mu.Unlock()

	wotDir, activeVer, manifest, err := s.activeContextLocked()
	if err != nil {
		return ActionResult{OK: false, Error: err.Error()}
	}
	slug := strings.TrimPrefix(strings.ToLower(modID), "nosmall.")
	if manifest != nil {
		for _, m := range manifest.Mods {
			if strings.EqualFold(m.ID, modID) && m.Slug != "" {
				slug = m.Slug
				break
			}
		}
	}
	removed, err := s.Ops.UninstallMod(wotDir, activeVer, modID, slug, deleteConfig)
	if err != nil {
		s.lastError = err.Error()
		return mapOpError(err)
	}
	s.lastError = ""
	return ActionResult{OK: true, RemovedCount: removed}
}

// UninstallAll removes all owned nosmall.* mods (and optionally configs / managed menu).
func (s *Service) UninstallAll(deleteConfig, deleteMenu bool) ActionResult {
	s.mu.Lock()
	defer s.mu.Unlock()

	wotDir, activeVer, manifest, err := s.activeContextLocked()
	if err != nil {
		return ActionResult{OK: false, Error: err.Error()}
	}
	installed, _ := wot.ScanActiveMods(wotDir, activeVer)
	slugByID := make(map[string]string)
	if manifest != nil {
		for _, m := range manifest.Mods {
			slugByID[strings.ToLower(m.ID)] = m.Slug
		}
	}
	seen := make(map[string]bool)
	removed := 0
	for _, pkg := range installed {
		lowID := strings.ToLower(pkg.ID)
		if !strings.HasPrefix(lowID, "nosmall.") || seen[lowID] {
			continue
		}
		seen[lowID] = true
		slug := slugByID[lowID]
		if slug == "" {
			slug = strings.TrimPrefix(lowID, "nosmall.")
		}
		n, err := s.Ops.UninstallMod(wotDir, activeVer, pkg.ID, slug, deleteConfig)
		if err != nil {
			s.lastError = err.Error()
			return mapOpError(err)
		}
		removed += n
	}
	if deleteMenu {
		n, err := s.Ops.UninstallMenu(wotDir, activeVer, &s.Store.State)
		if err != nil {
			s.lastError = err.Error()
			return mapOpError(err)
		}
		_ = s.Store.SaveState()
		removed += n
	}
	s.lastError = ""
	return ActionResult{OK: true, RemovedCount: removed}
}

// CleanupStale removes owned nosmall.* .wotmod files left in older mods/<ver>/ folders.
func (s *Service) CleanupStale() ActionResult {
	s.mu.Lock()
	defer s.mu.Unlock()

	wotDir, activeVer, _, err := s.activeContextLocked()
	if err != nil {
		return ActionResult{OK: false, Error: err.Error()}
	}
	removed, err := s.Ops.CleanupStaleFolders(wotDir, activeVer)
	if err != nil {
		s.lastError = err.Error()
		return mapOpError(err)
	}
	s.lastError = ""
	return ActionResult{OK: true, RemovedCount: removed}
}

// SkipManagerUpdate silences the update banner for a specific version.
func (s *Service) SkipManagerUpdate(version string) ActionResult {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.Store.Config.SkippedManagerVersion = strings.TrimSpace(version)
	if err := s.Store.SaveConfig(); err != nil {
		return ActionResult{OK: false, Error: err.Error()}
	}
	return ActionResult{OK: true}
}

// SelfUpdate downloads, verifies, atomically swaps the executable, and starts the new copy.
func (s *Service) SelfUpdate(ctx context.Context) ActionResult {
	s.mu.Lock()
	defer s.mu.Unlock()

	manifest := s.Store.State.CachedManifest
	if manifest == nil || manifest.Manager == nil {
		return ActionResult{OK: false, Error: "no manager update metadata available"}
	}
	if !selfupdate.CanSelfUpdate(s.ExePath) {
		return ActionResult{OK: false, Code: "readonly_exe", Error: "executable directory is read-only"}
	}
	if err := selfupdate.ApplyUpdate(ctx, s.Client, s.ExePath, *manifest.Manager); err != nil {
		s.lastError = err.Error()
		return ActionResult{OK: false, Error: err.Error()}
	}
	if s.BeforeRelaunch != nil {
		s.BeforeRelaunch()
	}
	if err := selfupdate.RelaunchNewBinary(s.ExePath); err != nil {
		return ActionResult{OK: false, Error: fmt.Sprintf("update applied but restart failed: %v", err)}
	}
	return ActionResult{OK: true, ShouldQuit: true}
}

// FolderPathFor returns a validated local folder path for Explorer opening.
func (s *Service) FolderPathFor(kind string) (string, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	switch kind {
	case "wot":
		if err := wot.ValidateWotDir(s.Store.Config.WoTDir); err != nil {
			return "", err
		}
		return s.Store.Config.WoTDir, nil
	case "mods":
		wotDir, ver, _, err := s.activeContextLocked()
		if err != nil {
			return "", err
		}
		return filepath.Join(wotDir, "mods", ver), nil
	case "data":
		return s.Store.DataDir, nil
	default:
		return "", errors.New("unknown folder kind")
	}
}
