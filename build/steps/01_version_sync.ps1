# Sync APP_VERSION in NSI from version.json
$ErrorActionPreference = "Stop"
$ver = "0.0.0"
if (Test-Path version.json) {
  try { $ver = (Get-Content version.json -Raw | ConvertFrom-Json).version } catch {}
}
$nsi = "installer\GGUF-Runner.nsi"
$txt = Get-Content $nsi -Raw
$txt2 = [regex]::Replace($txt, '!define APP_VERSION "[^"]+"', "!define APP_VERSION `"$ver`"")
Set-Content -Path $nsi -Value $txt2 -NoNewline
Write-Host "NSI APP_VERSION -> $ver"
