#!/usr/bin/env bun
// Render vertical Shorts from a JSON spec: bun make_shorts.mjs shorts.json out/ [id ...]
// App screens come from captures/ (gitignored; see universalConverter scripts/capture-reel-shots.sh).
// Mockup, icon and soundtrack come from the sibling universalConverter checkout.
import http from "node:http";
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { extname, join, normalize } from "node:path";
import puppeteer from "puppeteer-core";

const ROOT = import.meta.dir;
const TOOL = join(ROOT, "../universalConverter/tools/appstore-screenshots");
const { soundtrack } = await import(join(TOOL, "audio.mjs"));
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const PORT = 8733, FPS = 30, W = 1080, H = 1920;
const MIME = { ".html": "text/html", ".png": "image/png" };

const [specPath, outDir, ...only] = process.argv.slice(2);
if (!specPath || !outDir) { console.error("usage: bun make_shorts.mjs SPEC.json OUTPUT_DIR [id ...]"); process.exit(1); }
const spec = JSON.parse(await readFile(specPath, "utf8"));
const shorts = only.length ? spec.filter((s) => only.includes(s.id)) : spec;
await mkdir(outDir, { recursive: true });

// A missing capture would otherwise render a silent blank phone screen.
for (const { id, slug } of shorts) {
  const [from, to, ...rest] = id.split("-");
  const loc = rest.join("-") || "en"; // pt-BR and zh-Hans contain a hyphen
  const base = slug || `${from}-to-${to}`; // tool reels (open-rar, pdf-unlock…) name their captures
  const names = ["reel-home", ...["1-sheet", "2-setup", "3-result"].map((n) => `${base}-${n}`)];
  for (const n of names) if (!existsSync(join(ROOT, "captures", loc, `${n}.png`))) throw new Error(`${id}: missing capture ${loc}/${n}.png`);
}

const server = http.createServer(async (req, res) => {
  try {
    const rel = normalize(decodeURIComponent(req.url.split("?")[0])).replace(/^\/+/, "");
    if (rel.includes("..")) throw new Error("bad path");
    const body = await readFile(rel.startsWith("assets/") ? join(TOOL, rel) : join(ROOT, rel));
    res.writeHead(200, { "Content-Type": MIME[extname(rel)] || "application/octet-stream" });
    res.end(body);
  } catch { res.writeHead(404); res.end(); }
});
await new Promise((r) => server.listen(PORT, r));

const browser = await puppeteer.launch({ executablePath: CHROME, headless: "new", timeout: 120000, protocolTimeout: 300000, args: ["--force-device-scale-factor=1"] });
const page = await browser.newPage();
await page.setViewport({ width: W, height: H, deviceScaleFactor: 1 });
await page.goto(`http://localhost:${PORT}/shorts.html`, { waitUntil: "networkidle0" });
await page.waitForFunction("window.__ready === true", { timeout: 20000 });

for (const short of shorts) {
  const dur = await page.evaluate((s) => window.__load(s), short);
  await page.evaluate(() => Promise.all([window.__fonts, ...[...document.images].map((i) => i.decode())]));
  const events = await page.evaluate(() => [...document.querySelectorAll("[data-in]")].map((e) => ({
    t: +e.dataset.in, kind: e.querySelector(".icon") ? "logo" : e.querySelector(".ok") ? "ok" : e.dataset.fx })));
  const wav = join(tmpdir(), `short-${short.id}.wav`);
  await writeFile(wav, soundtrack(dur, events));
  const file = join(outDir, `${short.id}.mp4`);
  const ff = spawn("ffmpeg", ["-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", String(FPS), "-i", "-", "-i", wav,
    "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-shortest", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
    "-vf", "scale=out_range=tv,format=yuv420p", "-movflags", "+faststart", file], { stdio: ["pipe", "inherit", "inherit"] });
  for (let i = 0; i < dur * FPS; i++) {
    await page.evaluate((t) => window.__render(t), i / FPS);
    const shot = await page.screenshot({ type: "jpeg", quality: 95, clip: { x: 0, y: 0, width: W, height: H } });
    if (!ff.stdin.write(shot)) await new Promise((r) => ff.stdin.once("drain", r));
  }
  ff.stdin.end();
  await new Promise((r, j) => ff.on("close", (c) => (c ? j(new Error(`ffmpeg exit ${c}`)) : r())));
  console.log(file);
}
await browser.close();
server.close();
