package core

import (
	"sort"
	"strings"
)

// ComputeModViews compares manifest mods against scanned .wotmod files in the
// active game version folder. configExists is optional and may be nil.
func ComputeModViews(
	manifest *Manifest,
	installed []InstalledPkg,
	gameWoTVer string,
	configExists func(slug string) bool,
) []ModView {
	byID := make(map[string][]InstalledPkg)
	for _, pkg := range installed {
		if pkg.ID != "" {
			byID[strings.ToLower(pkg.ID)] = append(byID[strings.ToLower(pkg.ID)], pkg)
		}
	}

	seenIDs := make(map[string]bool)
	views := make([]ModView, 0)

	if manifest != nil {
		for _, m := range manifest.Mods {
			key := strings.ToLower(m.ID)
			seenIDs[key] = true
			matches := byID[key]
			sort.Slice(matches, func(i, j int) bool { return matches[i].FileName < matches[j].FileName })

			summaryCS := m.SummaryCS
			if summaryCS == "" {
				summaryCS = m.Description
			}
			summaryEN := m.SummaryEN
			if summaryEN == "" {
				summaryEN = m.Description
			}

			view := ModView{
				ID:                 m.ID,
				Slug:               m.Slug,
				Name:               m.Name,
				SummaryCS:          summaryCS,
				SummaryEN:          summaryEN,
				LatestVersion:      m.Version,
				VerifiedWoTVersion: m.VerifiedWoTVersion,
				PatchMismatch:      IsWoTPatchMismatch(gameWoTVer, m.VerifiedWoTVersion),
				AssetName:          m.AssetName,
				SizeBytes:          m.SizeBytes,
				DocsURL:            m.DocsURL,
				CanInstall:         true,
				InstalledFiles:     make([]string, 0, len(matches)),
			}
			if configExists != nil && m.Slug != "" {
				view.HasConfig = configExists(m.Slug)
			}

			for _, pkg := range matches {
				view.InstalledFiles = append(view.InstalledFiles, pkg.FileName)
			}

			switch len(matches) {
			case 0:
				view.Status = ModStatusNotInstalled
			case 1:
				pkg := matches[0]
				view.InstalledVersion = pkg.Version
				view.CanUninstall = true
				if isSameOrNewer(pkg, m) {
					view.Status = ModStatusUpToDate
				} else {
					view.Status = ModStatusUpdateAvailable
				}
			default:
				view.InstalledVersion = matches[len(matches)-1].Version
				view.CanUninstall = true
				view.Status = ModStatusDuplicate
			}
			view.CanConfigure = view.CanUninstall || view.HasConfig || m.ConfigSchema != nil
			views = append(views, view)
		}
	}

	// Include any local nosmall.* mods not present in the current manifest.
	localKeys := make([]string, 0)
	for idKey := range byID {
		if !seenIDs[idKey] && strings.HasPrefix(idKey, "nosmall.") {
			localKeys = append(localKeys, idKey)
		}
	}
	sort.Strings(localKeys)
	for _, idKey := range localKeys {
		matches := byID[idKey]
		sort.Slice(matches, func(i, j int) bool { return matches[i].FileName < matches[j].FileName })
		first := matches[0]
		slug := strings.TrimPrefix(idKey, "nosmall.")
		files := make([]string, 0, len(matches))
		for _, pkg := range matches {
			files = append(files, pkg.FileName)
		}
		hasCfg := false
		if configExists != nil {
			hasCfg = configExists(slug)
		}
		views = append(views, ModView{
			ID:               first.ID,
			Slug:             slug,
			Name:             slug,
			InstalledVersion: first.Version,
			Status:           ModStatusLocalOnly,
			InstalledFiles:   files,
			HasConfig:        hasCfg,
			CanConfigure:     true,
			CanInstall:       false,
			CanUninstall:     true,
		})
	}

	return views
}

func isSameOrNewer(pkg InstalledPkg, target ManifestMod) bool {
	cmp, err := CompareSemVerStrings(pkg.Version, target.Version)
	if err != nil {
		return strings.EqualFold(pkg.SHA256, target.SHA256)
	}
	if cmp > 0 {
		return true
	}
	if cmp < 0 {
		return false
	}
	if target.SHA256 != "" && pkg.SHA256 != "" {
		return strings.EqualFold(pkg.SHA256, target.SHA256)
	}
	return true
}

// MenuPackagePrefix extracts the stable prefix before "_<version>.wotmod".
func MenuPackagePrefix(filename string) string {
	idx := strings.LastIndexByte(filename, '_')
	if idx <= 0 {
		return strings.ToLower(strings.TrimSuffix(filename, ".wotmod"))
	}
	return strings.ToLower(filename[:idx+1])
}

// ComputeMenuView compares manifest.MenuBundle against installed packages and
// records of menu files installed by this Manager.
func ComputeMenuView(
	manifest *Manifest,
	installed []InstalledPkg,
	managedFiles map[string]ManagedMenuRecord,
) MenuView {
	view := MenuView{
		Status:   MenuStatusNotInstalled,
		Packages: make([]MenuPackageView, 0),
	}
	if manifest == nil || manifest.MenuBundle == nil || len(manifest.MenuBundle.Packages) == 0 {
		return view
	}

	view.Available = true
	view.BundleSizeBytes = manifest.MenuBundle.SizeBytes
	view.TotalCount = len(manifest.MenuBundle.Packages)

	managedByLower := make(map[string]ManagedMenuRecord, len(managedFiles))
	for name, rec := range managedFiles {
		managedByLower[strings.ToLower(name)] = rec
	}

	allUpToDate := true
	for _, pkg := range manifest.MenuBundle.Packages {
		prefix := MenuPackagePrefix(pkg.Filename)
		pv := MenuPackageView{
			Name:     pkg.Name,
			Repo:     pkg.Repo,
			Tag:      pkg.Tag,
			Filename: pkg.Filename,
		}
		var found *InstalledPkg
		for i := range installed {
			cand := &installed[i]
			if strings.HasPrefix(strings.ToLower(cand.FileName), prefix) {
				found = cand
				break
			}
		}
		if found != nil {
			pv.Present = true
			pv.LocalFile = found.FileName
			view.PresentCount++
			if _, ok := managedByLower[strings.ToLower(found.FileName)]; ok {
				pv.Managed = true
				view.ManagedCount++
				if pkg.SHA256 != "" && !strings.EqualFold(found.SHA256, pkg.SHA256) {
					allUpToDate = false
				}
				if !strings.EqualFold(found.FileName, pkg.Filename) {
					allUpToDate = false
				}
			} else {
				// Installed externally (e.g. modpack).
				allUpToDate = false
			}
		} else {
			allUpToDate = false
		}
		view.Packages = append(view.Packages, pv)
	}

	switch {
	case view.PresentCount == 0:
		view.Status = MenuStatusNotInstalled
		view.CanInstall = true
	case view.PresentCount < view.TotalCount:
		view.Status = MenuStatusPartial
		view.CanInstall = true
		view.CanUninstall = view.ManagedCount > 0
	case view.ManagedCount == view.TotalCount:
		if allUpToDate {
			view.Status = MenuStatusManagedOK
			view.CanInstall = false
		} else {
			view.Status = MenuStatusManagedUpdate
			view.CanInstall = true
		}
		view.CanUninstall = true
	default:
		// All menu packages exist but at least one was installed externally (e.g. Aslain).
		view.Status = MenuStatusExternal
		view.CanInstall = false
		view.CanUninstall = view.ManagedCount > 0
	}

	return view
}

// EvaluateManagerUpdate determines whether the running GUI should show an update banner.
func EvaluateManagerUpdate(localVer string, manifest *Manifest, skippedVer string, canSelfUpdate bool) ManagerUpdateInfo {
	info := ManagerUpdateInfo{
		CurrentVersion: localVer,
		CanSelfUpdate:  canSelfUpdate,
	}
	if manifest == nil {
		return info
	}
	info.ReleaseURL = manifest.ReleaseURL
	info.MinManagerVersion = manifest.MinManagerVersion

	localSV, localErr := ParseSemVer(localVer)
	if localErr == nil && manifest.MinManagerVersion != "" {
		if minSV, err := ParseSemVer(manifest.MinManagerVersion); err == nil {
			if CompareSemVer(localSV, minSV) < 0 {
				info.SchemaUnsupported = true
			}
		}
	}

	if manifest.Manager == nil {
		return info
	}
	info.LatestVersion = manifest.Manager.Version
	info.AssetName = manifest.Manager.AssetName
	info.SizeBytes = manifest.Manager.SizeBytes

	if localErr != nil {
		// Dev builds do not trigger bogus update banners unless schema is unsupported.
		return info
	}
	latestSV, err := ParseSemVer(manifest.Manager.Version)
	if err != nil {
		return info
	}
	if CompareSemVer(latestSV, localSV) > 0 {
		info.Available = true
		if skippedVer != "" && strings.EqualFold(strings.TrimPrefix(skippedVer, "v"), strings.TrimPrefix(manifest.Manager.Version, "v")) && !info.SchemaUnsupported {
			info.Skipped = true
		}
	}
	return info
}
