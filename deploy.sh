#!/usr/bin/env bash
# GlobeTax: build the website and deploy site + API to Vercel as one project (Ubuntu / macOS).
# Run from the globetax folder:   bash deploy.sh
# The first run asks you to sign in to Vercel in your browser and creates the project "globetax".
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"

echo "1/3 Building the website..."
(cd "$root/frontend" && npm install && npm run build)

echo "2/3 Copying the website into the backend..."
rm -rf "$root/backend/frontend_dist"
cp -r "$root/frontend/dist" "$root/backend/frontend_dist"

echo "3/3 Deploying to Vercel..."
cd "$root/backend"
if [ ! -f .vercel/project.json ]; then
  npx --yes vercel@latest link --yes --project globetax
fi
npx --yes vercel@latest deploy --prod --yes
echo "Done. The production address is printed above (https://....vercel.app)."
