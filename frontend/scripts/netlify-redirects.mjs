// Netlify: writes dist/_redirects after `npm run build`.
//
// Netlify hosts only the website. Every /api/* request is forwarded (proxied) to the GlobeTax
// API, whose address comes from the API_ORIGIN environment variable, e.g.
//   API_ORIGIN=https://globetax.vercel.app
// The browser only ever talks to the Netlify address, so no CORS setup is needed.
// All other paths get index.html so the page routes (/tax, /history, ...) work on reload.
import { existsSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const raw = (process.env.API_ORIGIN ?? "").trim().replace(/\/+$/, "");
if (!/^https:\/\/[^\s/]+$/.test(raw)) {
  console.error(
    "API_ORIGIN must be set to the HTTPS address of the GlobeTax API, with no path,\n" +
      "for example: API_ORIGIN=https://globetax.vercel.app\n" +
      `Got: ${raw ? JSON.stringify(raw) : "(not set)"}. The site was not prepared, so nothing broken gets deployed.`,
  );
  process.exit(1);
}

const dist = fileURLToPath(new URL("../dist/", import.meta.url));
if (!existsSync(`${dist}index.html`)) {
  console.error("dist/index.html not found: run `npm run build` first.");
  process.exit(1);
}

const rules = [
  `/api/*  ${raw}/api/:splat  200!`,
  "/*  /index.html  200",
  "",
].join("\n");
writeFileSync(`${dist}_redirects`, rules, "utf8");
console.log(`dist/_redirects written: /api/* -> ${raw}/api/*`);
