$ErrorActionPreference = "Stop"
$ManagerDir = $PSScriptRoot
$MetaPath = Join-Path $ManagerDir "manager_meta.json"
$DistDir = Join-Path $ManagerDir "dist"

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "  NOSMALL WOT MODS MANAGER - BUILD" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan

if (-not (Get-Command "go" -ErrorAction SilentlyContinue)) {
    Write-Error "CHYBA: Go kompilator nebyl nalezen v PATH."
    exit 1
}

$meta = Get-Content -Raw -Encoding UTF8 $MetaPath | ConvertFrom-Json
$version = [string]$meta.version
$assetName = [string]$meta.asset_name
$buildDate = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
$commit = ""
try {
    $gitOut = git -C $ManagerDir rev-parse --short HEAD 2>$null
    if ($LASTEXITCODE -eq 0) { $commit = ($gitOut | Out-String).Trim() }
} catch {}

Write-Host "[*] Verze: v$version ($buildDate)" -ForegroundColor Gray

$env:GOTOOLCHAIN = "local"
$env:CGO_ENABLED = "0"
$env:GOOS = "windows"
$env:GOARCH = "amd64"

if (-not (Test-Path $DistDir)) {
    New-Item -ItemType Directory -Path $DistDir -Force | Out-Null
}

$OutExe = Join-Path $DistDir $assetName
$ldflags = "-s -w -buildid= -H=windowsgui -X main.guiVersion=$version -X main.guiBuildCommit=$commit -X main.guiBuildDate=$buildDate"

Push-Location $ManagerDir
try {
    if (Get-Command "go-winres" -ErrorAction SilentlyContinue) {
        Write-Host "[*] Generuji Windows resource (.syso) s ikonou a metadaty..." -ForegroundColor Yellow
        go-winres make --in assets/winres/winres.json --out cmd/wot-mods-manager/rsrc --arch amd64 --file-version "$version.0" --product-version "$version"
        if ($LASTEXITCODE -ne 0) { throw "go-winres make selhal" }
    } else {
        Write-Host "[!] go-winres nenalezen, pouzivam existujici .syso" -ForegroundColor DarkYellow
    }

    Write-Host "[*] Spoustim go vet..." -ForegroundColor Yellow
    go vet ./...
    if ($LASTEXITCODE -ne 0) { throw "go vet selhal" }

    Write-Host "[*] Spoustim go test..." -ForegroundColor Yellow
    go test -count=1 ./...
    if ($LASTEXITCODE -ne 0) { throw "go test selhal" }

    Write-Host "[*] Kompiluji dist\$assetName..." -ForegroundColor Yellow
    go build -trimpath -buildvcs=false -ldflags="$ldflags" -o $OutExe ./cmd/wot-mods-manager
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $OutExe)) {
        throw "Kompilace WoT Mods Manager selhala!"
    }
} finally {
    Pop-Location
}

$sizeMB = [Math]::Round((Get-Item $OutExe).Length / 1MB, 2)
Write-Host "[OK] Build dokoncen: $OutExe ($sizeMB MB)" -ForegroundColor Green
Write-Host "======================================================================" -ForegroundColor Cyan
