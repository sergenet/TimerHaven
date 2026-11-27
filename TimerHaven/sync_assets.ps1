# Sync Android Assets to Expo (iOS)
#
# Copies the Android web assets into the iOS app's build input, which
# scripts/build-app-bundle.js then prunes down to the packed payload at
# TimerHaven/assets/app.
#
# Both paths resolve from this script's own location, so the sync works from any
# checkout. It used to hardcode two absolute paths from an older machine layout
# (C:\Users\Serge\AndroidStudioProjects\... -> C:\Users\Serge\TimerHavenApp\...).
# Run from a different checkout it quietly populated that other copy and left
# this app's build input missing altogether, so the iOS payload shipped pages
# that were days behind the site.
#
#   this script : <repo>\TimerHavenApp\TimerHaven\sync_assets.ps1
#   source      : <repo>\timerhavenNewApp-Android\app\src\main\assets
#   target      : <repo>\TimerHavenApp\TimerHaven\assets\www

param(
    [string]$SourceDir
)

$ErrorActionPreference = "Stop"

if ($SourceDir) {
    $sourceDir = [System.IO.Path]::GetFullPath($SourceDir)
} else {
    $sourceDir = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot "..\..\timerhavenNewApp-Android\app\src\main\assets"))
}

$targetDir = Join-Path $PSScriptRoot "assets\www"

# Fail loudly. A missing source used to leave the previous payload in place, which
# is exactly how the app ended up shipping stale pages with nothing to show for it.
if (!(Test-Path $sourceDir -PathType Container)) {
    throw "Android assets not found at $sourceDir. Check out timerhavenNewApp-Android beside TimerHavenApp, or pass -SourceDir."
}

# Create target directory if it doesn't exist
if (!(Test-Path $targetDir)) {
    New-Item -ItemType Directory -Force -Path $targetDir | Out-Null
}

# Define exclusion list for non-web-asset files
$excludeList = @(
    ".expo", "ios", "node_modules", ".idea", ".git", "_SYNCAPP",
    "App.js", "app.json", "eas.json", "package.json", "package-lock.json", "index.js",
    "*.bak", "*-debug.html", "* - Copy.html", "*-old.html"
)

# Copy all files and subdirectories, excluding the list above
Get-ChildItem -Path $sourceDir -Exclude $excludeList | ForEach-Object {
    Copy-Item -Path $_.FullName -Destination $targetDir -Recurse -Force
}

# The app's privacy policy is iOS-specific: it lives at the repo root, not in the
# Android assets. Syncing only from Android dropped it, and build-app-bundle.js
# takes it as the source for the bundled privacy.html (PAGE_OVERRIDES), so the app
# would have shipped without the /privacy.html every page links to.
$appPrivacy = Join-Path $PSScriptRoot "..\app-privacy.html"
if (Test-Path $appPrivacy) {
    Copy-Item -Path $appPrivacy -Destination (Join-Path $targetDir "app-privacy.html") -Force
} else {
    Write-Warning "app-privacy.html not found at $appPrivacy - the bundle will ship without /privacy.html"
}

Write-Host "Synchronized $sourceDir -> $targetDir"
Write-Host "Next: node scripts/build-app-bundle.js"
