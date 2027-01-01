//go:build windows

package main

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"sync"
	"sync/atomic"
	"time"

	"github.com/jchv/go-webview2"

	"wot-mods-manager/internal/instance"
	"wot-mods-manager/internal/selfupdate"
	"wot-mods-manager/internal/storage"
)

const webViewDataDirName = "NosmallWoTModsManager"

// Version metadata injected via -ldflags -X during build.
var (
	guiVersion     = "dev"
	guiBuildCommit = ""
	guiBuildDate   = ""
)

type jsEvaluator interface {
	Dispatch(func())
	Eval(string)
}

type uiDispatcher struct {
	mu     sync.RWMutex
	closed bool
	w      jsEvaluator
}

func (d *uiDispatcher) Close() {
	d.mu.Lock()
	d.closed = true
	d.mu.Unlock()
}

func (d *uiDispatcher) ResolveAsync(reqID int, fn func() any) {
	go func() {
		res := fn()
		d.resolve(reqID, res)
	}()
}

func (d *uiDispatcher) RunOnUI(fn func()) {
	d.mu.RLock()
	if d.closed || d.w == nil {
		d.mu.RUnlock()
		return
	}
	d.w.Dispatch(func() {
		d.mu.RLock()
		defer d.mu.RUnlock()
		if !d.closed {
			fn()
		}
	})
	d.mu.RUnlock()
}

func (d *uiDispatcher) resolve(reqID int, res any) {
	raw, err := json.Marshal(res)
	if err != nil {
		raw, _ = json.Marshal(ActionResult{OK: false, Error: err.Error()})
	}
	script := fmt.Sprintf("window._guiResolve(%d, %s);", reqID, string(raw))
	d.RunOnUI(func() {
		d.w.Eval(script)
	})
}

func webViewDataPath() string {
	base := os.Getenv("LOCALAPPDATA")
	if base == "" {
		return ""
	}
	return filepath.Join(base, webViewDataDirName, "WebView2")
}

func bindHandlers(w webview2.WebView, d *uiDispatcher, ctx context.Context, svc *Service, bootStart time.Time) {
	var bootMs atomic.Int64

	_ = w.Bind("guiInitReq", func(reqID int) {
		ms := bootMs.Load()
		if ms == 0 {
			measured := time.Since(bootStart).Milliseconds()
			if bootMs.CompareAndSwap(0, measured) {
				ms = measured
			} else {
				ms = bootMs.Load()
			}
		}
		d.ResolveAsync(reqID, func() any {
			return svc.Init(ms)
		})
	})

	_ = w.Bind("guiRefreshReq", func(reqID int, fetchOnline bool) {
		d.ResolveAsync(reqID, func() any {
			return svc.Refresh(ctx, fetchOnline)
		})
	})

	_ = w.Bind("guiGameStateReq", func(reqID int) {
		d.ResolveAsync(reqID, func() any {
			return map[string]bool{"game_running": svc.CheckGameRunning()}
		})
	})

	_ = w.Bind("guiResizeReq", func(desiredCSSHeight int) {
		if desiredCSSHeight < minResizeCSSHeight || desiredCSSHeight > maxResizeCSSHeight {
			return
		}
		d.RunOnUI(func() {
			resizeWindowToContent(w.Window(), desiredCSSHeight)
		})
	})

	_ = w.Bind("guiSetLanguageReq", func(reqID int, lang string) {
		d.ResolveAsync(reqID, func() any {
			return svc.SetLanguage(lang)
		})
	})

	_ = w.Bind("guiPickWotDirReq", func(reqID int, title string) {
		d.ResolveAsync(reqID, func() any {
			selected, err := PickFolderDialog(w.Window(), title)
			if err != nil {
				return ActionResult{OK: false, Error: err.Error()}
			}
			if selected == "" {
				return ActionResult{OK: false, Code: "cancelled"}
			}
			return svc.SetWoTDir(selected)
		})
	})

	_ = w.Bind("guiSetWotDirReq", func(reqID int, dir string) {
		d.ResolveAsync(reqID, func() any {
			return svc.SetWoTDir(dir)
		})
	})

	_ = w.Bind("guiOpenFolderReq", func(reqID int, kind string) {
		d.ResolveAsync(reqID, func() any {
			p, err := svc.FolderPathFor(kind)
			if err != nil {
				return ActionResult{OK: false, Error: err.Error()}
			}
			if err := OpenFolder(p); err != nil {
				return ActionResult{OK: false, Error: err.Error()}
			}
			return ActionResult{OK: true}
		})
	})

	_ = w.Bind("guiOpenUrlReq", func(reqID int, rawURL string) {
		d.ResolveAsync(reqID, func() any {
			if err := OpenURL(rawURL); err != nil {
				return ActionResult{OK: false, Error: err.Error()}
			}
			return ActionResult{OK: true}
		})
	})

	_ = w.Bind("guiInstallModReq", func(reqID int, modID string, forceMismatch bool) {
		d.ResolveAsync(reqID, func() any {
			return svc.InstallMod(ctx, modID, forceMismatch)
		})
	})

	_ = w.Bind("guiUpdateAllReq", func(reqID int, includeMenu bool, forceMismatch bool) {
		d.ResolveAsync(reqID, func() any {
			return svc.UpdateAll(ctx, includeMenu, forceMismatch)
		})
	})

	_ = w.Bind("guiUninstallModReq", func(reqID int, modID string, deleteConfig bool) {
		d.ResolveAsync(reqID, func() any {
			return svc.UninstallMod(modID, deleteConfig)
		})
	})

	_ = w.Bind("guiUninstallAllReq", func(reqID int, deleteConfig bool, deleteMenu bool) {
		d.ResolveAsync(reqID, func() any {
			return svc.UninstallAll(deleteConfig, deleteMenu)
		})
	})

	_ = w.Bind("guiInstallMenuReq", func(reqID int, forceMismatch bool) {
		d.ResolveAsync(reqID, func() any {
			return svc.InstallMenu(ctx, forceMismatch)
		})
	})

	_ = w.Bind("guiUninstallMenuReq", func(reqID int) {
		d.ResolveAsync(reqID, func() any {
			return svc.UninstallMenu()
		})
	})

	_ = w.Bind("guiCleanupStaleReq", func(reqID int) {
		d.ResolveAsync(reqID, func() any {
			return svc.CleanupStale()
		})
	})

	_ = w.Bind("guiSkipManagerUpdateReq", func(reqID int, version string) {
		d.ResolveAsync(reqID, func() any {
			return svc.SkipManagerUpdate(version)
		})
	})

	_ = w.Bind("guiSelfUpdateReq", func(reqID int) {
		d.ResolveAsync(reqID, func() any {
			res := svc.SelfUpdate(ctx)
			if res.ShouldQuit {
				go func() {
					time.Sleep(300 * time.Millisecond)
					d.RunOnUI(func() {
						w.Terminate()
					})
				}()
			}
			return res
		})
	})

	_ = w.Bind("guiGetModConfigReq", func(reqID int, modID string) {
		d.ResolveAsync(reqID, func() any {
			return svc.GetModConfig(modID)
		})
	})

	_ = w.Bind("guiSaveModConfigReq", func(reqID int, modID string, updatesJSON string) {
		d.ResolveAsync(reqID, func() any {
			return svc.SaveModConfig(modID, updatesJSON)
		})
	})

	_ = w.Bind("guiResetModConfigReq", func(reqID int, modID string) {
		d.ResolveAsync(reqID, func() any {
			return svc.ResetModConfig(modID)
		})
	})

	_ = w.Bind("guiOpenModConfigFolderReq", func(reqID int, modID string) {
		d.ResolveAsync(reqID, func() any {
			dir, err := svc.ModConfigFolder(modID)
			if err != nil {
				return ActionResult{OK: false, Error: err.Error()}
			}
			if err := OpenFolder(dir); err != nil {
				return ActionResult{OK: false, Error: err.Error()}
			}
			return ActionResult{OK: true}
		})
	})
}

func main() {
	bootStart := time.Now()
	exePath, _ := os.Executable()

	// When relaunching after a self-update, .old briefly exists while the previous
	// process finishes exiting; wait up to 3 s for the single-instance lock.
	waitLock := time.Duration(0)
	if exePath != "" {
		if _, err := os.Stat(exePath + ".old"); err == nil {
			waitLock = 3 * time.Second
		}
	}
	releaseLock, lockErr := instance.Acquire(waitLock)
	if lockErr != nil {
		FocusExistingWindow()
		os.Exit(0)
	}
	defer releaseLock()

	if exePath != "" {
		selfupdate.CleanupOldBinary(exePath)
	}

	dataDir, fallback := storage.ResolveDataDir(exePath, os.Getenv("LOCALAPPDATA"))
	store, err := storage.Open(dataDir, fallback)
	if err != nil {
		showFatalBox(appTitle, err.Error())
		os.Exit(1)
	}

	html, err := bundledHTML()
	if err != nil {
		showFatalBox(appTitle, err.Error())
		os.Exit(1)
	}

	w := webview2.NewWithOptions(webview2.WebViewOptions{
		Debug:     false,
		AutoFocus: true,
		DataPath:  webViewDataPath(),
		WindowOptions: webview2.WindowOptions{
			Title:  windowTitle(guiVersion),
			Width:  winWidth,
			Height: winHeight,
			Center: true,
		},
	})
	if w == nil {
		showFatalBox(appTitle, "Failed to start WebView2. Please verify Microsoft Edge WebView2 Runtime is installed.")
		os.Exit(1)
	}
	defer w.Destroy()

	w.SetSize(winMinWidth, winMinHeight, webview2.HintMin)
	w.SetSize(winWidth, winHeight, webview2.HintNone)
	applyWindowIcon(w.Window())
	applyWindowTheme(w.Window())

	svc := NewService(exePath, guiVersion, guiBuildCommit, guiBuildDate, store)
	svc.BeforeRelaunch = releaseLock
	queryCtx, cancel := context.WithCancel(context.Background())
	dispatcher := &uiDispatcher{w: w}
	bindHandlers(w, dispatcher, queryCtx, svc, bootStart)

	w.SetHtml(html)
	w.Run()

	dispatcher.Close()
	cancel()
}
