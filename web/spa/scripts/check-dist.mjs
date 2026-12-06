// Build output checks (11-web.md 14 "빌드", 8): our own chunks (not vendor-*) never name
// `dangerouslySetInnerHTML`; no chunk carries the local token route or a User Pool ID; the
// build has no config.json (it is written at deploy time) and index.html has no inline script.
import { readdir, readFile } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const dist = resolve(dirname(fileURLToPath(import.meta.url)), "../dist");
const POOL_ID = /\b[a-z]{2}-[a-z]+-\d_[A-Za-z0-9]{6,}\b/;
const problems = [];

async function files(dir) {
  const out = [];
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) out.push(...(await files(path)));
    else out.push(path);
  }
  return out;
}

const all = await files(dist);
for (const path of all) {
  const name = path.slice(dist.length + 1);
  if (name === "config.json") problems.push("config.json must not be in the build");
  if (!/\.(js|html|css)$/.test(name)) continue;
  const text = await readFile(path, "utf8");
  const own = !name.startsWith("assets/vendor-");
  if (own && text.includes("dangerouslySetInnerHTML"))
    problems.push(name + ": dangerouslySetInnerHTML");
  if (text.includes("/api/dev/token")) problems.push(name + ": local token route");
  if (POOL_ID.test(text)) problems.push(name + ": User Pool ID-like string");
  if (name === "index.html" && /<script(?![^>]*\bsrc=)[^>]*>/.test(text)) {
    problems.push("index.html: inline script (CSP script-src 'self')");
  }
}
if (!all.some((p) => p.endsWith("index.html"))) problems.push("index.html missing");

if (problems.length > 0) {
  console.error("check-dist failed:\n  " + problems.join("\n  "));
  process.exit(1);
}
console.log("check-dist ok: " + all.length + " files");
