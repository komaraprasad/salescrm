# Run on your Windows PC (in the project folder) to pack the code for upload to the server:
#     powershell -ExecutionPolicy Bypass -File deploy\make_bundle.ps1
# Creates ..\salescrm.tar.gz next to the project. Leaves out your local database, virtual environment and caches.
$ErrorActionPreference = "Stop"
$project = Split-Path -Parent $PSScriptRoot
$out = Join-Path (Split-Path -Parent $project) "salescrm.tar.gz"
Push-Location $project
try {
    tar.exe -czf $out `
        --exclude=.venv --exclude=__pycache__ --exclude=.pytest_cache --exclude=var `
        --exclude=staticfiles --exclude=db.sqlite3 --exclude="*.sqlite3" --exclude=.env --exclude="fake_*" `
        .
    Write-Host ("Bundle ready: {0} ({1:N0} KB)" -f $out, ((Get-Item $out).Length / 1KB))
} finally { Pop-Location }
