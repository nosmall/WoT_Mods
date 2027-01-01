package core

import (
	"path/filepath"
	"testing"
)

func TestParseAndCompareSemVer(t *testing.T) {
	cases := []struct {
		a, b string
		want int
	}{
		{"1.0.0", "1.0.0", 0},
		{"v1.2.3", "1.2.3", 0},
		{"0.4.0", "0.4.1", -1},
		{"1.10.0", "1.2.9", 1},
		{"2.0.0+abc", "1.9.9", 1},
	}
	for _, tc := range cases {
		got, err := CompareSemVerStrings(tc.a, tc.b)
		if err != nil {
			t.Fatalf("CompareSemVerStrings(%q, %q) unexpected error: %v", tc.a, tc.b, err)
		}
		if got != tc.want {
			t.Fatalf("CompareSemVerStrings(%q, %q) = %d, want %d", tc.a, tc.b, got, tc.want)
		}
	}
	if _, err := ParseSemVer("dev"); err == nil {
		t.Fatal("expected error for dev version")
	}
}

func TestParseWoTVersion(t *testing.T) {
	v1, err := ParseWoTVersion("2.4.2.2")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	v2, err := ParseWoTVersion("2.4.3.0")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if CompareWoTVersion(v1, v2) >= 0 {
		t.Fatal("expected 2.4.2.2 < 2.4.3.0")
	}
	if !IsWoTPatchMismatch("2.4.3.0", "2.4.2.2") {
		t.Fatal("expected mismatch")
	}
	if IsWoTPatchMismatch("2.4.2.2", "2.4.2.2") {
		t.Fatal("expected no mismatch")
	}
	if IsWoTPatchMismatch("", "2.4.2.2") {
		t.Fatal("expected no mismatch when game version empty")
	}
}

func TestValidateURLsAndPaths(t *testing.T) {
	okURLs := []string{
		"https://github.com/nosmall/WoT_Mods/releases/latest/download/manifest.json",
		"https://objects.githubusercontent.com/some/object",
		"https://release-assets.githubusercontent.com/some/asset",
	}
	for _, u := range okURLs {
		if err := ValidateDownloadURL(u); err != nil {
			t.Fatalf("expected valid download URL %q, got: %v", u, err)
		}
	}
	badURLs := []string{
		"http://github.com/nosmall/WoT_Mods/releases/latest",
		"https://evil.example.com/a.exe",
		"https://github.com.evil.com/a.exe",
		"https://user:pass@github.com/nosmall/WoT_Mods",
		"file:///etc/passwd",
	}
	for _, u := range badURLs {
		if err := ValidateDownloadURL(u); err == nil {
			t.Fatalf("expected download URL %q to be rejected", u)
		}
	}

	if err := ValidateBrowserURL("https://github.com/nosmall/WoT_Mods/releases/tag/wot-2.4.2.2-r1"); err != nil {
		t.Fatalf("unexpected browser URL rejection: %v", err)
	}
	if err := ValidateBrowserURL("javascript:alert(1)"); err == nil {
		t.Fatal("expected javascript URL to be rejected")
	}
	if err := ValidateBrowserURL("https://github.com/other/repo"); err == nil {
		t.Fatal("expected unrelated repo to be rejected")
	}

	if err := ValidateAPIURL("https://api.github.com/repos/nosmall/WoT_Mods/releases/latest"); err != nil {
		t.Fatalf("expected valid API URL, got: %v", err)
	}
	for _, badAPI := range []string{
		"http://api.github.com/repos/nosmall/WoT_Mods/releases/latest",
		"https://api.github.com/repos/other/repo/releases/latest",
		"https://github.com/nosmall/WoT_Mods",
		"https://user:pass@api.github.com/repos/nosmall/WoT_Mods/releases/latest",
	} {
		if err := ValidateAPIURL(badAPI); err == nil {
			t.Fatalf("expected API URL %q to be rejected", badAPI)
		}
	}

	if err := ValidateSafeFilename("nosmall.auto_collector_0.4.1.wotmod"); err != nil {
		t.Fatalf("unexpected filename rejection: %v", err)
	}
	for _, bad := range []string{"../a.wotmod", "a/b.wotmod", `a\b.wotmod`, ""} {
		if err := ValidateSafeFilename(bad); err == nil {
			t.Fatalf("expected unsafe filename %q to be rejected", bad)
		}
	}

	base := t.TempDir()
	if err := ValidatePathWithin(base, filepath.Join(base, "sub", "file.wotmod")); err != nil {
		t.Fatalf("expected path within base: %v", err)
	}
	if err := ValidatePathWithin(base, filepath.Join(base, "..", "escape.wotmod")); err == nil {
		t.Fatal("expected traversal path to be rejected")
	}
}

func TestComputeModViews(t *testing.T) {
	manifest := &Manifest{
		Mods: []ManifestMod{
			{ID: "nosmall.a", Slug: "a", Name: "Mod A", Version: "1.0.0", VerifiedWoTVersion: "2.4.2.2", SHA256: "aaa"},
			{ID: "nosmall.b", Slug: "b", Name: "Mod B", Version: "0.4.1", VerifiedWoTVersion: "2.4.2.2", SHA256: "bbb"},
			{ID: "nosmall.c", Slug: "c", Name: "Mod C", Version: "2.0.0", VerifiedWoTVersion: "2.4.2.2", SHA256: "ccc"},
			{ID: "nosmall.d", Slug: "d", Name: "Mod D", Version: "1.0.0", VerifiedWoTVersion: "2.4.2.2", SHA256: "ddd"},
		},
	}
	installed := []InstalledPkg{
		{ID: "nosmall.a", Version: "1.0.0", SHA256: "aaa", FileName: "nosmall.a_1.0.0.wotmod"},
		{ID: "nosmall.b", Version: "0.4.0", SHA256: "old", FileName: "nosmall.b_0.4.0.wotmod"},
		{ID: "nosmall.d", Version: "0.9.0", SHA256: "x1", FileName: "nosmall.d_0.9.0.wotmod"},
		{ID: "nosmall.d", Version: "1.0.0", SHA256: "ddd", FileName: "nosmall.d_1.0.0.wotmod"},
		{ID: "nosmall.legacy", Version: "0.1.0", SHA256: "zzz", FileName: "nosmall.legacy_0.1.0.wotmod"},
		{ID: "other.author.mod", Version: "9.9.9", SHA256: "oth", FileName: "other.mod_9.9.9.wotmod"},
	}

	views := ComputeModViews(manifest, installed, "2.4.3.0", func(slug string) bool { return slug == "a" })
	if len(views) != 5 {
		t.Fatalf("got %d views, want 5 (4 manifest + 1 local nosmall.*)", len(views))
	}
	want := map[string]string{
		"nosmall.a":      ModStatusUpToDate,
		"nosmall.b":      ModStatusUpdateAvailable,
		"nosmall.c":      ModStatusNotInstalled,
		"nosmall.d":      ModStatusDuplicate,
		"nosmall.legacy": ModStatusLocalOnly,
	}
	for _, v := range views {
		if v.Status != want[v.ID] {
			t.Fatalf("mod %s status = %q, want %q", v.ID, v.Status, want[v.ID])
		}
		if v.ID == "nosmall.a" && (!v.HasConfig || !v.PatchMismatch) {
			t.Fatalf("mod a expected HasConfig=true and PatchMismatch=true, got %+v", v)
		}
	}
}

func TestComputeMenuView(t *testing.T) {
	manifest := &Manifest{
		MenuBundle: &ManifestMenuBundle{
			SizeBytes: 1234,
			Packages: []ManifestMenuPackage{
				{Name: "MSA", Filename: "izeberg.modssettingsapi_1.7.0.wotmod", SHA256: "s1"},
				{Name: "MLA", Filename: "me.poliroid.modslistapi_1.6.0.wotmod", SHA256: "s2"},
			},
		},
	}

	// Not installed
	mv := ComputeMenuView(manifest, nil, nil)
	if mv.Status != MenuStatusNotInstalled || !mv.CanInstall || mv.CanUninstall {
		t.Fatalf("expected not_installed, got %+v", mv)
	}

	// External (modpack)
	ext := []InstalledPkg{
		{FileName: "izeberg.modssettingsapi_1.6.9.wotmod", SHA256: "old1"},
		{FileName: "me.poliroid.modslistapi_1.5.0.wotmod", SHA256: "old2"},
	}
	mv = ComputeMenuView(manifest, ext, nil)
	if mv.Status != MenuStatusExternal || mv.CanInstall || mv.CanUninstall {
		t.Fatalf("expected external protected menu, got %+v", mv)
	}

	// Managed up-to-date
	mng := []InstalledPkg{
		{FileName: "izeberg.modssettingsapi_1.7.0.wotmod", SHA256: "s1"},
		{FileName: "me.poliroid.modslistapi_1.6.0.wotmod", SHA256: "s2"},
	}
	records := map[string]ManagedMenuRecord{
		"izeberg.modssettingsapi_1.7.0.wotmod": {Filename: "izeberg.modssettingsapi_1.7.0.wotmod"},
		"me.poliroid.modslistapi_1.6.0.wotmod": {Filename: "me.poliroid.modslistapi_1.6.0.wotmod"},
	}
	mv = ComputeMenuView(manifest, mng, records)
	if mv.Status != MenuStatusManagedOK || mv.CanInstall || !mv.CanUninstall {
		t.Fatalf("expected managed_ok, got %+v", mv)
	}

	// Managed update available
	mngOld := []InstalledPkg{
		{FileName: "izeberg.modssettingsapi_1.6.0.wotmod", SHA256: "old1"},
		{FileName: "me.poliroid.modslistapi_1.6.0.wotmod", SHA256: "s2"},
	}
	recordsOld := map[string]ManagedMenuRecord{
		"izeberg.modssettingsapi_1.6.0.wotmod": {Filename: "izeberg.modssettingsapi_1.6.0.wotmod"},
		"me.poliroid.modslistapi_1.6.0.wotmod": {Filename: "me.poliroid.modslistapi_1.6.0.wotmod"},
	}
	mv = ComputeMenuView(manifest, mngOld, recordsOld)
	if mv.Status != MenuStatusManagedUpdate || !mv.CanInstall || !mv.CanUninstall {
		t.Fatalf("expected managed_update, got %+v", mv)
	}
}

func TestEvaluateManagerUpdate(t *testing.T) {
	m := &Manifest{
		MinManagerVersion: "1.0.0",
		ReleaseURL:        "https://github.com/nosmall/WoT_Mods/releases/tag/wot-2.4.2.2-r2",
		Manager:           &ManifestManager{Version: "1.2.0", AssetName: "WoT_Mods_Manager.exe"},
	}
	u := EvaluateManagerUpdate("1.0.0", m, "", true)
	if !u.Available || u.Skipped || u.SchemaUnsupported {
		t.Fatalf("expected update available, got %+v", u)
	}
	uSkipped := EvaluateManagerUpdate("1.0.0", m, "1.2.0", true)
	if !uSkipped.Available || !uSkipped.Skipped {
		t.Fatalf("expected skipped update, got %+v", uSkipped)
	}
	uOldSchema := EvaluateManagerUpdate("0.9.0", m, "1.2.0", true)
	if !uOldSchema.SchemaUnsupported || uOldSchema.Skipped {
		t.Fatalf("expected schema_unsupported overriding skip, got %+v", uOldSchema)
	}
	uSame := EvaluateManagerUpdate("1.2.0", m, "", true)
	if uSame.Available {
		t.Fatalf("expected no update when versions equal, got %+v", uSame)
	}
}

func TestSameSemVerWithDifferentSHAIsUpToDate(t *testing.T) {
	manifest := &Manifest{
		Mods: []ManifestMod{
			{ID: "nosmall.a", Slug: "a", Name: "Mod A", Version: "0.4.1", SHA256: "newbuildhash"},
		},
	}
	installed := []InstalledPkg{
		{ID: "nosmall.a", Version: "0.4.1", SHA256: "oldbuildhash", FileName: "nosmall.a_0.4.1.wotmod"},
	}
	views := ComputeModViews(manifest, installed, "2.4.2.2", nil)
	if len(views) != 1 || views[0].Status != ModStatusUpToDate {
		t.Fatalf("expected same SemVer to be up_to_date regardless of rebuild hash, got %+v", views)
	}
}
