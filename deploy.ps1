# GlobeTax: build the website and deploy site + API to Vercel as one project (Windows PowerShell).
# Run from the globetax folder:   .\deploy.ps1
# The first run asks you to sign in to Vercel in your browser and creates the project "globetax".
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot

Write-Host "1/3 Building the website..." -ForegroundColor Cyan
Push-Location "$root\frontend"
npm install
if ($LASTEXITCODE -ne 0) { throw "npm install failed" }
npm run build
if ($LASTEXITCODE -ne 0) { throw "Website build failed" }
Pop-Location

Write-Host "2/3 Copying the website into the backend..." -ForegroundColor Cyan
$dist = "$root\backend\frontend_dist"
if (Test-Path $dist) { Remove-Item -Recurse -Force $dist }
Copy-Item -Recurse "$root\frontend\dist" $dist

Write-Host "3/3 Deploying to Vercel..." -ForegroundColor Cyan
Push-Location "$root\backend"
if (-not (Test-Path ".vercel\project.json")) {
    npx --yes vercel@latest link --yes --project globetax
    if ($LASTEXITCODE -ne 0) { throw "Linking the Vercel project failed" }
}
npx --yes vercel@latest deploy --prod --yes
if ($LASTEXITCODE -ne 0) { throw "Deploy failed" }
Pop-Location
Write-Host "Done. The production address is printed above (https://....vercel.app)." -ForegroundColor Green
