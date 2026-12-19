# GlobeTax: deploy the website to Netlify (Windows PowerShell).
# Netlify hosts the website; /api/* is forwarded to the GlobeTax API at -ApiOrigin
# (deploy the API first with .\deploy.ps1, which prints its https://....vercel.app address).
#
# Run from the globetax folder:
#   powershell -ExecutionPolicy Bypass -File .\deploy-netlify.ps1 -ApiOrigin https://globetax.vercel.app
# The first run asks you to sign in to Netlify in your browser and to create (or pick) a site.
param(
    [Parameter(Mandatory = $true)][string]$ApiOrigin
)
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot

Write-Host "1/3 Checking the API at $ApiOrigin ..." -ForegroundColor Cyan
try {
    $health = Invoke-RestMethod -Uri "$($ApiOrigin.TrimEnd('/'))/api/health" -TimeoutSec 60
    Write-Host "    API answered: $($health.status)"
} catch {
    throw "The API at $ApiOrigin did not answer /api/health. Deploy it first (.\deploy.ps1) and check the address."
}

Write-Host "2/3 Building the website..." -ForegroundColor Cyan
Push-Location "$root\frontend"
npm install
if ($LASTEXITCODE -ne 0) { throw "npm install failed" }
npm run build
if ($LASTEXITCODE -ne 0) { throw "Website build failed" }
$env:API_ORIGIN = $ApiOrigin
node scripts/netlify-redirects.mjs
if ($LASTEXITCODE -ne 0) { throw "Writing the Netlify redirect rules failed" }
Pop-Location

Write-Host "3/3 Deploying to Netlify..." -ForegroundColor Cyan
Push-Location $root
npx --yes netlify-cli@latest deploy --prod --dir "$root\frontend\dist"
if ($LASTEXITCODE -ne 0) { throw "Netlify deploy failed" }
Pop-Location
Write-Host "Done. Your site address is the 'Production URL' printed above (https://....netlify.app)." -ForegroundColor Green
