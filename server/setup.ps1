# Einrichtung des Zähl-Servers bei Cloudflare (einmalig).
#   powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Step db      # Datenbank anlegen + Tabelle
#   powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Step deploy  # Worker veröffentlichen
#   powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Step secret  # Admin-Schlüssel erzeugen und setzen
# Voraussetzung: «npx wrangler@4 login» wurde ausgeführt.
param([Parameter(Mandatory = $true)][ValidateSet("db", "deploy", "secret")][string]$Step)

$ErrorActionPreference = "Stop"
$env:NODE_OPTIONS = "--use-system-ca"   # Zertifikate aus Windows verwenden (Virenscanner/VPN)
$npx = "C:\Program Files\nodejs\npx.cmd"
Set-Location $PSScriptRoot

function Invoke-Wrangler {
    & $npx --yes wrangler@4 @args
    if ($LASTEXITCODE -ne 0) { throw "wrangler $($args -join ' ') ist fehlgeschlagen" }
}

if ($Step -eq "db") {
    $list = (& $npx --yes wrangler@4 d1 list --json) -join "`n" | ConvertFrom-Json
    $db = $list | Where-Object { $_.name -eq "study-app-eth" } | Select-Object -First 1
    if (-not $db) {
        Invoke-Wrangler d1 create study-app-eth
        $list = (& $npx --yes wrangler@4 d1 list --json) -join "`n" | ConvertFrom-Json
        $db = $list | Where-Object { $_.name -eq "study-app-eth" } | Select-Object -First 1
    }
    if (-not $db) { throw "Datenbank wurde nicht gefunden" }
    $toml = Get-Content wrangler.toml -Raw -Encoding UTF8
    $toml = $toml -replace 'database_id = ".*"', "database_id = `"$($db.uuid)`""
    [IO.File]::WriteAllText((Join-Path $PSScriptRoot "wrangler.toml"), $toml, (New-Object Text.UTF8Encoding $false))
    Invoke-Wrangler d1 execute study-app-eth --remote --file schema.sql -y
    Write-Host "OK: Datenbank $($db.uuid) eingerichtet"
}

if ($Step -eq "deploy") {
    Invoke-Wrangler deploy
}

if ($Step -eq "secret") {
    # Zufälliger Schlüssel (64 Hex-Zeichen). Wird nur gespeichert, nie angezeigt.
    $bytes = New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $token = -join ($bytes | ForEach-Object { $_.ToString("x2") })
    $dir = Join-Path ([Environment]::GetFolderPath("MyDocuments")) "StudyAppETH"
    New-Item -ItemType Directory -Force $dir | Out-Null
    $json = '{"token": "' + $token + '"}'
    [IO.File]::WriteAllText((Join-Path $dir "admin.json"), $json, (New-Object Text.UTF8Encoding $false))
    $token | & $npx --yes wrangler@4 secret put ADMIN_TOKEN
    if ($LASTEXITCODE -ne 0) { throw "Secret konnte nicht gesetzt werden" }
    Write-Host "OK: Admin-Schlüssel gesetzt und in $dir\admin.json gespeichert"
}
