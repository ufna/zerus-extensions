// Optional Playwright smoke tests. Intercept every request, including at a
// GitHub Pages-style subpath. No desktop URL handler or external site is used.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const { mkdirSync, existsSync } = require("node:fs");
const { join } = require("node:path");
const { entries } = require("../catalog.json");

const dist = join(__dirname, "dist");
const output = process.argv[2];
const origin = "https://fixture.test";
const expected = entries.map(({ manifest, digest }) =>
  "zerus://extension/install?id=" + manifest.id + "&digest=" + digest);

async function check(browser, base, js) {
  const page = await browser.newPage({ javaScriptEnabled: js, reducedMotion: "reduce" });
  page.setDefaultTimeout(4000);
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
  await page.route("**/*", route => {
    const { origin: host, pathname } = new URL(route.request().url());
    const file = pathname.slice(base.length) || "index.html";
    if (host !== origin || !pathname.startsWith(base) || !existsSync(join(dist, file))) {
      errors.push(route.request().url());
      return route.abort();
    }
    return route.fulfill({ path: join(dist, file) });
  });
  const hrefs = () => page.locator(".install").evaluateAll(links => links.map(a => a.href));
  async function inspect(name) {
    for (const width of [1440, 1100, 820, 390, 320]) {
      await page.setViewportSize({ width, height: 980 });
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
        name + " overflows at " + width);
      if (output && js && (width === 1440 || width === 390)) {
        const path = join(output, name + (width === 390 ? "-mobile" : "") + ".png");
        await page.screenshot({path, fullPage: true, animations: "disabled"});
      }
    }
  }
  for (const lang of ["en", "ru"]) {
    const home = origin + base + (lang === "ru" ? "ru/index.html" : "");
    const suffix = lang === "ru" ? "-ru" : "";
    await page.goto(home);
    assert.deepEqual(await hrefs(), expected);
    assert.match(await page.locator(".help").textContent(), /Zerus Dev/);
    await inspect("overview" + suffix);
    for (const [i, {manifest}] of entries.entries()) {
      await page.locator("article .details").nth(i).click();
      assert.equal(await page.locator("#id").textContent(), manifest.id);
      assert.deepEqual(await hrefs(), [expected[i]]);
      assert.match(await page.locator(".note").textContent(), /Zerus Dev/);
      if (entries[i].digest === "ad39e5a8cd02c121f4cd38e20b04b91bfa60ec451e3ccd8775ccc9282fcb86f1") {
        assert.match(await page.locator(".lead").textContent(), /all your computers|все компьютеры/);
      }
      assert.equal(await page.locator("html").getAttribute("lang"), lang);
      await inspect((i === 0 ? "detail" : "detail-" + manifest.id) + suffix);
      if (await page.locator("figure").count()) {
        assert(await page.locator("figure img").evaluate(img => img.naturalWidth > 0 && !!img.alt));
        if (js) {
          await page.locator("figure a").click();
          await page.locator("dialog[open]").waitFor();
          await page.keyboard.press("Escape");
          assert(!await page.locator("dialog").isVisible());
        }
      }
      await page.locator(".manual summary").click();
      assert(await page.locator(".manual p").isVisible());
      await page.locator(".back").click();
    }
  }
  if (js && entries.some(e => e.manifest.id === "kiln.batch-watch")) {
    await page.goto(origin + base);
    await page.keyboard.press("/");
    assert(await page.locator("#query").evaluate(el => el === document.activeElement));
    await page.keyboard.type("KiLn BaTch");
    assert.equal(await page.locator("article:visible").count(), 1);
    await page.locator(".languages a").click();
    assert.equal(await page.locator("#query").inputValue(), "KiLn BaTch");
    await page.locator("#query").fill("вызовов инструментов");
    assert(await page.locator(".batch-watch").isVisible());
    await page.locator("#query").fill("<script>no match</script>");
    await page.locator("#empty button").click();
    assert.equal(await page.locator("article:visible").count(), entries.length);
    await page.locator("[data-slot='Session-inspector']").click();
    assert.equal(await page.locator("article:visible").count(),
      entries.filter(e => e.manifest.contributes.some(c => c.slot === "session.inspector/1")).length);
    await page.locator("article:visible .install").first().evaluate(a => {
      a.addEventListener("click", e => e.preventDefault(), { once: true });
      a.click();
    });
    await page.locator(".hint:visible a").click();
    assert(await page.locator("#manual p").isVisible());
  }
  assert.deepEqual(errors, []);
  await page.close();
}

(async () => {
  if (output) mkdirSync(output, { recursive: true });
  const browser = await chromium.launch();
  try {
    await check(browser, "/zerus-extensions/", true);
    await check(browser, "/", false);
    console.log("Catalog and package pages passed with and without JavaScript.");
  } finally { await browser.close(); }
})();
