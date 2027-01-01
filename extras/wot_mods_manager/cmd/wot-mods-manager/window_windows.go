//go:build windows

package main

import (
	"errors"
	"fmt"
	"math"
	"os"
	"runtime"
	"strings"
	"syscall"
	"unsafe"

	"golang.org/x/sys/windows"

	"wot-mods-manager/internal/core"
)

const (
	appTitle                     = "Nosmall WoT Mods Manager"
	winWidth                     = 560
	winHeight                    = 680
	winMinWidth                  = 480
	winMinHeight                 = 500
	winMaxHeight                 = 880
	winMaxWorkRatio              = 0.88
	defaultDPI                   = 96
	minResizeCSSHeight           = 260
	maxResizeCSSHeight           = 2000
	resizeEpsilonPx              = 2
	mbIconError                  = 0x00000010
	wmSetIcon                    = 0x0080
	iconSmall                    = 0
	iconBig                      = 1
	dwmwaUseImmersiveDarkMode    = 20
	dwmwaUseImmersiveDarkModeOld = 19
	dwmwaBorderColor             = 34
	dwmwaCaptionColor            = 35
	// Win32 COLORREF uses 0x00BBGGRR (#111317 caption, #2D333F border).
	dwmCaptionColorRef      = 0x00171311
	dwmBorderColorRef       = 0x003F332D
	monitorDefaultToNearest = 2
	swpNoZOrder             = 0x0004
	swpNoActivate           = 0x0010
	bifReturnOnlyFSDirs     = 0x0001
	bifNewDialogStyle       = 0x0040
	bifNoNewFolderButton    = 0x0200
	coinitApartmentThreaded = 0x2
	swShowNormal            = 1
	swRestore               = 9
)

var (
	user32                    = windows.NewLazySystemDLL("user32.dll")
	kernel32                  = windows.NewLazySystemDLL("kernel32.dll")
	dwmapi                    = windows.NewLazySystemDLL("dwmapi.dll")
	shell32                   = windows.NewLazySystemDLL("shell32.dll")
	ole32                     = windows.NewLazySystemDLL("ole32.dll")
	procMessageBoxW           = user32.NewProc("MessageBoxW")
	procLoadIconW             = user32.NewProc("LoadIconW")
	procSendMessageW          = user32.NewProc("SendMessageW")
	procGetWindowTextW        = user32.NewProc("GetWindowTextW")
	procIsWindowVisible       = user32.NewProc("IsWindowVisible")
	procShowWindow            = user32.NewProc("ShowWindow")
	procSetForegroundWindow   = user32.NewProc("SetForegroundWindow")
	procGetDpiForWindow       = user32.NewProc("GetDpiForWindow")
	procGetWindowRect         = user32.NewProc("GetWindowRect")
	procGetClientRect         = user32.NewProc("GetClientRect")
	procSetWindowPos          = user32.NewProc("SetWindowPos")
	procIsZoomed              = user32.NewProc("IsZoomed")
	procMonitorFromWindow     = user32.NewProc("MonitorFromWindow")
	procGetMonitorInfoW       = user32.NewProc("GetMonitorInfoW")
	procGetModuleHandleW      = kernel32.NewProc("GetModuleHandleW")
	procGetUserDefaultLocale  = kernel32.NewProc("GetUserDefaultLocaleName")
	procDwmSetWindowAttribute = dwmapi.NewProc("DwmSetWindowAttribute")
	procSHBrowseForFolderW    = shell32.NewProc("SHBrowseForFolderW")
	procSHGetPathFromIDListW  = shell32.NewProc("SHGetPathFromIDListW")
	procShellExecuteW         = shell32.NewProc("ShellExecuteW")
	procCoInitializeEx        = ole32.NewProc("CoInitializeEx")
	procCoUninitialize        = ole32.NewProc("CoUninitialize")
	procCoTaskMemFree         = ole32.NewProc("CoTaskMemFree")

	focusTargetHWND uintptr
	focusCallback   = syscall.NewCallback(func(hwnd uintptr, _ uintptr) uintptr {
		if vis, _, _ := procIsWindowVisible.Call(hwnd); vis == 0 {
			return 1
		}
		var buf [256]uint16
		n, _, _ := procGetWindowTextW.Call(hwnd, uintptr(unsafe.Pointer(&buf[0])), uintptr(len(buf)))
		if n == 0 {
			return 1
		}
		title := syscall.UTF16ToString(buf[:n])
		if strings.HasPrefix(title, appTitle) {
			focusTargetHWND = hwnd
			return 0
		}
		return 1
	})
)

type winRect struct {
	Left, Top, Right, Bottom int32
}

type monitorInfo struct {
	CbSize    uint32
	RcMonitor winRect
	RcWork    winRect
	DwFlags   uint32
}

type browseInfoW struct {
	HwndOwner      uintptr
	PidlRoot       uintptr
	PszDisplayName *uint16
	LpszTitle      *uint16
	UlFlags        uint32
	Lpfn           uintptr
	LParam         uintptr
	IImage         int32
}

func shortVersionLabel(v string) string {
	v = strings.TrimSpace(v)
	if idx := strings.IndexByte(v, '+'); idx >= 0 {
		v = v[:idx]
	}
	if v == "" || v == "dev" {
		return v
	}
	if strings.HasPrefix(v, "v") {
		return v
	}
	return "v" + v
}

func windowTitle(guiVer string) string {
	s := shortVersionLabel(guiVer)
	if s == "" {
		return appTitle
	}
	return fmt.Sprintf("%s %s", appTitle, s)
}

func computeTargetWindowHeight(desiredClientCSS, frameH, dpi, workTop, workBottom int) int {
	if dpi <= 0 {
		dpi = defaultDPI
	}
	scale := float64(dpi) / float64(defaultDPI)
	desiredPx := int(math.Round(float64(desiredClientCSS)*scale)) + frameH
	minPx := int(math.Round(float64(winMinHeight) * scale))
	maxPx := int(math.Round(float64(winMaxHeight) * scale))
	if workBottom > workTop {
		workMax := int(math.Round(float64(workBottom-workTop) * winMaxWorkRatio))
		if workMax < maxPx {
			maxPx = workMax
		}
		if maxPx < minPx {
			minPx = maxPx
		}
	}
	if desiredPx < minPx {
		return minPx
	}
	if desiredPx > maxPx {
		return maxPx
	}
	return desiredPx
}

func computeWindowTop(curTop, targetH, workTop, workBottom int) int {
	if workBottom <= workTop {
		return curTop
	}
	top := curTop
	if top+targetH > workBottom {
		top = workBottom - targetH
	}
	if top < workTop {
		top = workTop
	}
	return top
}

func applyWindowTheme(hwnd unsafe.Pointer) {
	if hwnd == nil {
		return
	}
	dark := uint32(1)
	hr, _, _ := procDwmSetWindowAttribute.Call(uintptr(hwnd), dwmwaUseImmersiveDarkMode, uintptr(unsafe.Pointer(&dark)), unsafe.Sizeof(dark))
	if hr != 0 {
		_, _, _ = procDwmSetWindowAttribute.Call(uintptr(hwnd), dwmwaUseImmersiveDarkModeOld, uintptr(unsafe.Pointer(&dark)), unsafe.Sizeof(dark))
	}
	caption := uint32(dwmCaptionColorRef)
	_, _, _ = procDwmSetWindowAttribute.Call(uintptr(hwnd), dwmwaCaptionColor, uintptr(unsafe.Pointer(&caption)), unsafe.Sizeof(caption))
	border := uint32(dwmBorderColorRef)
	_, _, _ = procDwmSetWindowAttribute.Call(uintptr(hwnd), dwmwaBorderColor, uintptr(unsafe.Pointer(&border)), unsafe.Sizeof(border))
}

func applyWindowIcon(hwnd unsafe.Pointer) {
	if hwnd == nil {
		return
	}
	hInst, _, _ := procGetModuleHandleW.Call(0)
	name, err := windows.UTF16PtrFromString("APP")
	if err != nil {
		return
	}
	hIcon, _, _ := procLoadIconW.Call(hInst, uintptr(unsafe.Pointer(name)))
	if hIcon == 0 {
		return
	}
	_, _, _ = procSendMessageW.Call(uintptr(hwnd), wmSetIcon, iconSmall, hIcon)
	_, _, _ = procSendMessageW.Call(uintptr(hwnd), wmSetIcon, iconBig, hIcon)
}

func resizeWindowToContent(hwnd unsafe.Pointer, desiredClientCSS int) {
	if hwnd == nil || desiredClientCSS < minResizeCSSHeight || desiredClientCSS > maxResizeCSSHeight {
		return
	}
	if zoomed, _, _ := procIsZoomed.Call(uintptr(hwnd)); zoomed != 0 {
		return
	}
	var wr, cr winRect
	if r, _, _ := procGetWindowRect.Call(uintptr(hwnd), uintptr(unsafe.Pointer(&wr))); r == 0 {
		return
	}
	if r, _, _ := procGetClientRect.Call(uintptr(hwnd), uintptr(unsafe.Pointer(&cr))); r == 0 {
		return
	}
	curW := int(wr.Right - wr.Left)
	curH := int(wr.Bottom - wr.Top)
	frameH := curH - int(cr.Bottom-cr.Top)
	if frameH < 0 {
		frameH = 0
	}
	dpi := defaultDPI
	if procGetDpiForWindow.Find() == nil {
		if d, _, _ := procGetDpiForWindow.Call(uintptr(hwnd)); d > 0 {
			dpi = int(d)
		}
	}
	workTop, workBottom := 0, 0
	if mon, _, _ := procMonitorFromWindow.Call(uintptr(hwnd), monitorDefaultToNearest); mon != 0 {
		mi := monitorInfo{CbSize: uint32(unsafe.Sizeof(monitorInfo{}))}
		if r, _, _ := procGetMonitorInfoW.Call(mon, uintptr(unsafe.Pointer(&mi))); r != 0 {
			workTop = int(mi.RcWork.Top)
			workBottom = int(mi.RcWork.Bottom)
		}
	}
	targetH := computeTargetWindowHeight(desiredClientCSS, frameH, dpi, workTop, workBottom)
	newTop := computeWindowTop(int(wr.Top), targetH, workTop, workBottom)
	if absInt(targetH-curH) <= resizeEpsilonPx && absInt(newTop-int(wr.Top)) <= resizeEpsilonPx {
		return
	}
	_, _, _ = procSetWindowPos.Call(uintptr(hwnd), 0, uintptr(int32(wr.Left)), uintptr(int32(newTop)), uintptr(int32(curW)), uintptr(int32(targetH)), swpNoZOrder|swpNoActivate)
}

func absInt(n int) int {
	if n < 0 {
		return -n
	}
	return n
}

func showFatalBox(title, msg string) {
	t, errT := windows.UTF16PtrFromString(title)
	m, errM := windows.UTF16PtrFromString(msg)
	if errT != nil || errM != nil {
		fmt.Fprintf(os.Stderr, "%s: %s\n", title, msg)
		return
	}
	_, _, _ = procMessageBoxW.Call(0, uintptr(unsafe.Pointer(m)), uintptr(unsafe.Pointer(t)), mbIconError)
}

// FocusExistingWindow restores and focuses an already-running Manager window.
func FocusExistingWindow() bool {
	focusTargetHWND = 0
	_ = windows.EnumWindows(focusCallback, nil)
	if focusTargetHWND == 0 {
		return false
	}
	_, _, _ = procShowWindow.Call(focusTargetHWND, swRestore)
	_, _, _ = procSetForegroundWindow.Call(focusTargetHWND)
	return true
}

// DetectWindowsLocale returns "cs" for Czech/Slovak locales and "en" otherwise.
func DetectWindowsLocale() string {
	var buf [85]uint16
	r, _, _ := procGetUserDefaultLocale.Call(uintptr(unsafe.Pointer(&buf[0])), uintptr(len(buf)))
	if r == 0 {
		return "en"
	}
	loc := strings.ToLower(windows.UTF16ToString(buf[:]))
	if strings.HasPrefix(loc, "cs") || strings.HasPrefix(loc, "sk") {
		return "cs"
	}
	return "en"
}

// PickFolderDialog opens the native Windows folder chooser without spawning PowerShell.
func PickFolderDialog(owner unsafe.Pointer, title string) (string, error) {
	runtime.LockOSThread()
	defer runtime.UnlockOSThread()

	hr, _, _ := procCoInitializeEx.Call(0, coinitApartmentThreaded)
	if hr == 0 || hr == 1 {
		defer procCoUninitialize.Call()
	}

	titlePtr, err := windows.UTF16PtrFromString(title)
	if err != nil {
		return "", err
	}
	dispBuf := make([]uint16, windows.MAX_PATH)
	bi := browseInfoW{
		HwndOwner:      uintptr(owner),
		PszDisplayName: &dispBuf[0],
		LpszTitle:      titlePtr,
		UlFlags:        bifReturnOnlyFSDirs | bifNewDialogStyle | bifNoNewFolderButton,
	}
	pidl, _, _ := procSHBrowseForFolderW.Call(uintptr(unsafe.Pointer(&bi)))
	if pidl == 0 {
		return "", nil
	}
	defer procCoTaskMemFree.Call(pidl)

	pathBuf := make([]uint16, 32768)
	ok, _, _ := procSHGetPathFromIDListW.Call(pidl, uintptr(unsafe.Pointer(&pathBuf[0])))
	if ok == 0 {
		return "", errors.New("could not resolve selected folder path")
	}
	return syscall.UTF16ToString(pathBuf), nil
}

// OpenURL opens a validated GitHub HTTPS URL in the default browser.
func OpenURL(rawURL string) error {
	if err := core.ValidateBrowserURL(rawURL); err != nil {
		return err
	}
	return shellOpen(rawURL)
}

// OpenFolder opens an existing local folder in Windows Explorer.
func OpenFolder(dir string) error {
	info, err := os.Stat(dir)
	if err != nil || !info.IsDir() {
		return fmt.Errorf("folder does not exist: %s", dir)
	}
	return shellOpen(dir)
}

func shellOpen(target string) error {
	verb, err := windows.UTF16PtrFromString("open")
	if err != nil {
		return err
	}
	t, err := windows.UTF16PtrFromString(target)
	if err != nil {
		return err
	}
	r, _, _ := procShellExecuteW.Call(0, uintptr(unsafe.Pointer(verb)), uintptr(unsafe.Pointer(t)), 0, 0, swShowNormal)
	if r <= 32 {
		return fmt.Errorf("ShellExecuteW failed with code %d", r)
	}
	return nil
}
