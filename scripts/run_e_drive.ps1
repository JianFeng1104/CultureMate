param(
    [switch]$SeedDemo,
    [switch]$Lan,
    [int]$Port = 5001
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if ([System.IO.Path]::GetPathRoot($ProjectRoot) -ne "E:\") {
    throw "Safety check failed: the project must be stored on drive E. Current path: $ProjectRoot"
}

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $VenvPython -PathType Leaf)) {
    throw "The E-drive virtual environment was not found. Run .\scripts\setup_e_drive.ps1 first."
}

$env:TEMP = Join-Path $ProjectRoot ".tmp"
$env:TMP = $env:TEMP
$env:PIP_CACHE_DIR = Join-Path $ProjectRoot ".cache\pip"
$env:PYTHONPYCACHEPREFIX = Join-Path $ProjectRoot ".cache\pycache"
$env:CULTUREMATE_ENV = "development"
if (-not $env:CULTUREMATE_SECRET_KEY) {
    $env:CULTUREMATE_SECRET_KEY = "culturemate-e-drive-local-development"
}
New-Item -ItemType Directory -Force -Path $env:TEMP, $env:PIP_CACHE_DIR, $env:PYTHONPYCACHEPREFIX | Out-Null

$HostAddress = if ($Lan) { "0.0.0.0" } else { "127.0.0.1" }
Push-Location $ProjectRoot
try {
    Write-Host "Applying CultureMate database migrations..."
    & $VenvPython -m flask --app run:app db upgrade
    if ($LASTEXITCODE -ne 0) {
        throw "CultureMate database migration failed."
    }
    & $VenvPython -m flask --app run:app seed-languages
    if ($LASTEXITCODE -ne 0) {
        throw "CultureMate language catalog initialization failed."
    }
    if ($SeedDemo) {
        & $VenvPython -m flask --app run:app seed-demo
    }
    Write-Host "CultureMate is starting on $HostAddress`:$Port"
    if ($Lan) {
        Write-Host "Use ipconfig to find this PC's Wi-Fi IPv4 address, then open http://IP-ADDRESS`:$Port on the phone."
    }
    & $VenvPython -m flask --app run:app run --host $HostAddress --port $Port --no-debugger --no-reload
}
finally {
    Pop-Location
}
