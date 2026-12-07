#!/usr/bin/env bash
# GlobeTax: deploy the website to Netlify (Ubuntu / macOS).
# Netlify hosts the website; /api/* is forwarded to the GlobeTax API at the given address
# (deploy the API first with `bash deploy.sh`, which prints its https://....vercel.app address).
#
# Run from the globetax folder:
#   bash deploy-netlify.sh https://globetax.vercel.app
# The first run asks you to sign in to Netlify in your browser and to create (or pick) a site.
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
api="${1:-}"
if [ -z "$api" ]; then
  echo "Usage: bash deploy-netlify.sh https://YOUR-API.vercel.app" >&2
  exit 1
fi

echo "1/3 Checking the API at $api ..."
if ! curl -fsS --max-time 60 "${api%/}/api/health" >/dev/null; then
  echo "The API at $api did not answer /api/health. Deploy it first (bash deploy.sh) and check the address." >&2
  exit 1
fi

echo "2/3 Building the website..."
cd "$root/frontend"
npm install
npm run build
API_ORIGIN="$api" node scripts/netlify-redirects.mjs

echo "3/3 Deploying to Netlify..."
cd "$root"
npx --yes netlify-cli@latest deploy --prod --dir "$root/frontend/dist"
echo "Done. Your site address is the 'Production URL' printed above (https://....netlify.app)."
