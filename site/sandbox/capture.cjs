// Optional. Run with the path to a trusted Zerus client with its dependencies.
const { chromium } = require("playwright");
const { copyFileSync, mkdtempSync, rmSync, symlinkSync, writeFileSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { join, resolve } = require("node:path");
const { createRequire } = require("node:module");
const { pathToFileURL } = require("node:url");

async function capture(root, client) {
  const local = createRequire(join(client, "package.json"));
  const { build } = await import(pathToFileURL(local.resolve("vite")));
  const solid = local("vite-plugin-solid").default ?? local("vite-plugin-solid");
  for (const dir of ["src", "node_modules"]) symlinkSync(join(client, dir), join(root, dir), "dir");
  copyFileSync(join(__dirname, "fixture.tsx"), join(root, "fixture.tsx"));
  copyFileSync(join(__dirname, "../../catalog.json"), join(root, "catalog.json"));
  writeFileSync(join(root, "index.html"), '<!doctype html><meta charset="UTF-8"><body><script type="module" src="/fixture.tsx"></script>');
  await build({root, configFile: false, publicDir: false, cacheDir: join(root, "cache"),
    logLevel: "warn", plugins: [solid()], build: {rolldownOptions: {output: {strictExecutionOrder: true}}}});
  const browser = await chromium.launch();
  try {
    for (const [id, check] of [["batch-watch", "Matched 39 of 97"], ["fleet-pulse", "Current data"],
                              ["shift-handoff", "Subagent activity"]]) {
      const page = await browser.newPage({viewport: {width: id === "fleet-pulse" ? 350 : 402, height: 600},
        deviceScaleFactor: 2, colorScheme: "dark", reducedMotion: "reduce"});
      page.on("pageerror", e => console.error(e));
      await page.route("**/*", route => {
        const {origin, pathname} = new URL(route.request().url());
        if (origin !== "https://fixture.test") return route.abort();
        return route.fulfill({path: join(root, "dist", pathname)});
      });
      await page.goto("https://fixture.test/index.html#kiln." + id);
      await page.getByText(check, {exact: false}).first().waitFor({timeout: 5000});
      await page.locator("main").screenshot({animations: "disabled", path: join(__dirname, "../assets", id + ".png")});
      await page.close();
    }
  } finally { await browser.close(); }
}

const root = mkdtempSync(join(tmpdir(), "zerus-preview-"));
capture(root, resolve(process.argv[2])).finally(() => rmSync(root, {force: true, recursive: true}));
