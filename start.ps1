param($BuildFrontend = $false)
Set-Location $PSScriptRoot

Write-Host "Reaction Library — starting ..." -ForegroundColor Cyan

if ($BuildFrontend -or !(Test-Path frontend\dist\index.html)) {
    Write-Host "Building frontend..." -ForegroundColor Yellow
    & npm.cmd --prefix frontend run build
    if ($LASTEXITCODE -ne 0) { Write-Error "Frontend build failed."; exit 1 }
}

if (!(Test-Path backend\seeds\seed_images.json)) {
    Write-Host "Generating offline demo seeds..." -ForegroundColor Yellow
    python -m backend.make_seeds
}

python -m backend.launch
