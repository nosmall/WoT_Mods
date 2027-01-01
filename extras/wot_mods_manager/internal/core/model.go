package core

// Manifest is the schema_version=1 JSON published in each GitHub Release.
type Manifest struct {
	SchemaVersion     int                 `json:"schema_version"`
	MinManagerVersion string              `json:"min_manager_version"`
	ReleaseTag        string              `json:"release_tag"`
	PublishedAt       string              `json:"published_at"`
	WoTVersion        string              `json:"wot_version"`
	Repo              string              `json:"repo"`
	ReleaseURL        string              `json:"release_url"`
	Manager           *ManifestManager    `json:"manager,omitempty"`
	Mods              []ManifestMod       `json:"mods"`
	MenuBundle        *ManifestMenuBundle `json:"menu_bundle,omitempty"`
}

// ManifestManager describes the latest WoT_Mods_Manager.exe release asset.
type ManifestManager struct {
	Version     string `json:"version"`
	AssetName   string `json:"asset_name"`
	ExeName     string `json:"exe_name,omitempty"`
	DownloadURL string `json:"download_url"`
	SHA256      string `json:"sha256"`
	ExeSHA256   string `json:"exe_sha256,omitempty"`
	SizeBytes   int64  `json:"size_bytes"`
}

// ManifestMod describes a single owned .wotmod package.
type ManifestMod struct {
	ID                  string   `json:"id"`
	Slug                string   `json:"slug"`
	Name                string   `json:"name"`
	Version             string   `json:"version"`
	VerifiedWoTVersion  string   `json:"verified_wot_version"`
	Description         string   `json:"description"`
	SummaryCS           string   `json:"summary_cs"`
	SummaryEN           string   `json:"summary_en"`
	AssetName           string   `json:"asset_name"`
	DownloadURL         string   `json:"download_url"`
	SHA256              string   `json:"sha256"`
	SizeBytes           int64    `json:"size_bytes"`
	DocsURL             string   `json:"docs_url"`
	ConfigAppDataSub    []string      `json:"config_appdata_subpath"`
	ConfigLegacyRelPath string        `json:"config_legacy_relpath"`
	ConfigSchema        *ConfigSchema `json:"config_schema,omitempty"`
}

// ManifestMenuBundle describes menu_dependencies.zip and its upstream packages.
type ManifestMenuBundle struct {
	AssetName   string                `json:"asset_name"`
	DownloadURL string                `json:"download_url"`
	SHA256      string                `json:"sha256"`
	SizeBytes   int64                 `json:"size_bytes"`
	Packages    []ManifestMenuPackage `json:"packages"`
}

// ManifestMenuPackage describes one upstream .wotmod inside menu_dependencies.zip.
type ManifestMenuPackage struct {
	Name      string `json:"name"`
	Author    string `json:"author"`
	Repo      string `json:"repo"`
	Tag       string `json:"tag"`
	License   string `json:"license"`
	Filename  string `json:"filename"`
	SHA256    string `json:"sha256"`
	SizeBytes int64  `json:"size_bytes"`
}

// InstalledPkg represents a scanned .wotmod archive on disk.
type InstalledPkg struct {
	FilePath      string `json:"file_path"`
	FileName      string `json:"file_name"`
	ID            string `json:"id"`
	Version       string `json:"version"`
	SHA256        string `json:"sha256"`
	SizeBytes     int64  `json:"size_bytes"`
	VersionFolder string `json:"version_folder"`
}

// ManagedMenuRecord tracks a menu .wotmod installed by this Manager.
type ManagedMenuRecord struct {
	Filename    string `json:"filename"`
	SHA256      string `json:"sha256"`
	PackageID   string `json:"package_id"`
	Version     string `json:"version"`
	InstalledAt string `json:"installed_at"`
}

// ModStatus values returned to the UI.
const (
	ModStatusUpToDate        = "up_to_date"
	ModStatusUpdateAvailable = "update_available"
	ModStatusNotInstalled    = "not_installed"
	ModStatusDuplicate       = "duplicate"
	ModStatusLocalOnly       = "local_only"
)

// ModView combines manifest metadata and local install state for one mod card.
type ModView struct {
	ID                 string   `json:"id"`
	Slug               string   `json:"slug"`
	Name               string   `json:"name"`
	SummaryCS          string   `json:"summary_cs"`
	SummaryEN          string   `json:"summary_en"`
	LatestVersion      string   `json:"latest_version"`
	InstalledVersion   string   `json:"installed_version"`
	VerifiedWoTVersion string   `json:"verified_wot_version"`
	Status             string   `json:"status"`
	PatchMismatch      bool     `json:"patch_mismatch"`
	AssetName          string   `json:"asset_name"`
	SizeBytes          int64    `json:"size_bytes"`
	DocsURL            string   `json:"docs_url"`
	InstalledFiles     []string `json:"installed_files"`
	HasConfig          bool     `json:"has_config"`
	CanConfigure       bool     `json:"can_configure"`
	CanInstall         bool     `json:"can_install"`
	CanUninstall       bool     `json:"can_uninstall"`
}

// MenuStatus values returned to the UI.
const (
	MenuStatusManagedOK     = "managed_ok"
	MenuStatusManagedUpdate = "managed_update"
	MenuStatusExternal      = "external"
	MenuStatusPartial       = "partial"
	MenuStatusNotInstalled  = "not_installed"
)

// MenuPackageView describes one menu dependency inside MenuView.
type MenuPackageView struct {
	Name      string `json:"name"`
	Repo      string `json:"repo"`
	Tag       string `json:"tag"`
	Filename  string `json:"filename"`
	Present   bool   `json:"present"`
	Managed   bool   `json:"managed"`
	LocalFile string `json:"local_file,omitempty"`
}

// MenuView summarizes the optional in-game menu dependencies.
type MenuView struct {
	Available       bool              `json:"available"`
	Status          string            `json:"status"`
	BundleSizeBytes int64             `json:"bundle_size_bytes"`
	ManagedCount    int               `json:"managed_count"`
	PresentCount    int               `json:"present_count"`
	TotalCount      int               `json:"total_count"`
	CanInstall      bool              `json:"can_install"`
	CanUninstall    bool              `json:"can_uninstall"`
	Packages        []MenuPackageView `json:"packages"`
}

// ManagerUpdateInfo describes whether a newer Manager executable is available.
type ManagerUpdateInfo struct {
	Available         bool   `json:"available"`
	Skipped           bool   `json:"skipped"`
	SchemaUnsupported bool   `json:"schema_unsupported"`
	CanSelfUpdate     bool   `json:"can_self_update"`
	CurrentVersion    string `json:"current_version"`
	LatestVersion     string `json:"latest_version"`
	MinManagerVersion string `json:"min_manager_version"`
	AssetName         string `json:"asset_name"`
	ReleaseURL        string `json:"release_url"`
	SizeBytes         int64  `json:"size_bytes"`
}

// StaleFolder reports forgotten nosmall.*.wotmod files in an older mods/<ver>/ folder.
type StaleFolder struct {
	Version string   `json:"version"`
	Path    string   `json:"path"`
	Files   []string `json:"files"`
}

// DetectedInstall represents a discovered valid World of Tanks installation.
type DetectedInstall struct {
	Path    string `json:"path"`
	Source  string `json:"source"`
	Version string `json:"version"`
}

// DiagInfo holds read-only troubleshooting info for the Diagnostics modal.
type DiagInfo struct {
	GUIVersion       string `json:"gui_version"`
	GUIBuildDate     string `json:"gui_build_date"`
	GUICommit        string `json:"gui_commit"`
	Author           string `json:"author"`
	RepoURL          string `json:"repo_url"`
	ExePath          string `json:"exe_path"`
	DataDir          string `json:"data_dir"`
	PortableFallback bool   `json:"portable_fallback"`
	ManifestSource   string `json:"manifest_source"`
	ManifestETag     string `json:"manifest_etag"`
	WoTVersionSource string `json:"wot_version_source"`
	ActiveModsDir    string `json:"active_mods_dir"`
	ActivePkgCount   int    `json:"active_pkg_count"`
	LastError        string `json:"last_error,omitempty"`
}

// AppSnapshot is the complete state payload sent to the embedded WebView2 UI.
type AppSnapshot struct {
	GUIVersion      string            `json:"gui_version"`
	Language        string            `json:"language"`
	Online          bool              `json:"online"`
	OfflineReason   string            `json:"offline_reason,omitempty"`
	LastCheckedUTC  string            `json:"last_checked_utc,omitempty"`
	ReleaseTag      string            `json:"release_tag,omitempty"`
	ReleaseURL      string            `json:"release_url,omitempty"`
	ReleaseWoTVer   string            `json:"release_wot_version,omitempty"`
	WoTDir          string            `json:"wot_dir"`
	WoTDirValid     bool              `json:"wot_dir_valid"`
	WoTDirError     string            `json:"wot_dir_error,omitempty"`
	DetectedWoTDirs []DetectedInstall `json:"detected_wot_dirs"`
	GameWoTVersion  string            `json:"game_wot_version"`
	GameRunning     bool              `json:"game_running"`
	PatchMismatch   bool              `json:"patch_mismatch"`
	ManagerUpdate   ManagerUpdateInfo `json:"manager_update"`
	Mods            []ModView         `json:"mods"`
	Menu            MenuView          `json:"menu"`
	StaleFolders    []StaleFolder     `json:"stale_folders"`
	StaleFileCount  int               `json:"stale_file_count"`
	UpdateCount     int               `json:"update_count"`
	MissingCount    int               `json:"missing_count"`
	OwnedCount      int               `json:"owned_count"`
	Diag            DiagInfo          `json:"diag"`
}
