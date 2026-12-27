#!/usr/bin/env python3
"""Build a relocatable static site from the trusted, reviewed desktop selection."""

import hashlib
from html import escape
from pathlib import Path
import re
import shutil
import sys
import tempfile
from urllib.parse import urlencode

from content import EXAMPLES, RUSSIAN

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "catalog"))
import listing
import official
import review

REPO = "https://github.com/ufna/zerus-extensions"
AUTHOR = "https://github.com/ufna/zerus/blob/main/docs/extension-author.md"
UPDATES = "https://github.com/ufna/zerus/blob/main/docs/installation.md#checking-for-updates"
LABEL = r"[a-z](?:[a-z0-9-]{0,38}[a-z0-9])?"
SLOTS = {
    "session.inspector/1": "Session inspector",
    "overview.metric/1": "Overview",
    "sessions.view/1": "Sessions",
    "teams.phase/1": "Team phase",
}
MANUAL = ("In Zerus, open Settings → Extensions → Catalog and search for the package ID. "
          "If the catalog or version is missing, check Settings → Updates for a recent Dev build. "
          "Stable 0.51.0 predates the catalog.")
IMPORT = ("To use this version without waiting for a bundled catalog update, save its JSON file. "
          "In Zerus open Settings → Extensions → More → Import. "
          "Review the package ID, version, SHA-256 and permissions. You need a compatible API. "
          "A saved file will not receive future withdrawal notices on its own.")
REVIEW = ("Opening the review from this page requires a recent Zerus Dev build with extension links. "
          "Check the publisher and permissions before installing, then enable the package in My extensions.")


def selection(path):
    data = review.document(path, official.MAX_BYTES)
    if data["schema"] != 1 or len(data["entries"]) > official.MAX_ENTRIES:
        raise ValueError("unexpected selection schema or size")
    withdrawn = {(item["id"], item["version"]) for item in data["withdrawn"]}
    retired = {item["digest"] for item in data["withdrawn"]}
    seen = set()
    for entry in data["entries"]:
        manifest = entry["manifest"]
        key, version = manifest["id"], manifest["version"]
        if (len(key) > 96 or not re.fullmatch(rf"{LABEL}(?:\.{LABEL})+", key)
                or key.partition(".")[0] != entry["namespace"] or key in seen):
            raise ValueError("invalid or duplicate package ID")
        seen.add(key)
        digest = hashlib.sha256(official.encoded(manifest)[:-1]).hexdigest()
        if (digest != entry["digest"] or manifest["schema"] != 1 or digest in retired
                or (key, version) in withdrawn):
            raise ValueError(f"{key} has a mismatched or withdrawn manifest")
        listing.validate(entry["listing"], key, version)
    return data["entries"], withdrawn


# Only these site-owned paths are used for artwork. Listing text is never SVG.
PATHS = {
    "search": "M20 20l-5-5M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0",
    "close": "M6 6l12 12M6 18 18 6",
    "right": "M4 12h16m-6-6 6 6-6 6",
    "back": "M20 12H4m6-6-6 6 6 6",
    "out": "M6 18 18 6M7 6h11v11",
    "install": "M12 3v12m-5-5 5 5 5-5M4 15v4q0 2 2 2h12q2 0 2-2v-4",
    "globe": "M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 1 1 19 0M3 12h18M12 2.5q-8 9.5 0 19 8-9.5 0-19",
    "batch-watch": "M3 5.5 5 7.5 9 3.5M3 13l2 2 4-4M13 6h8m-8 7h8M3 20h18",
    "fleet-pulse": "M2 12h5l3-9 4.5 18 3-9H22",
    "shift-handoff": "M3 8h17l-5-5m6 13H4l5 5",
    "other": "M3 7l9-5 9 5-9 5-9-5Zm0 5 9 5 9-5M3 17l9 5 9-5",
    "expand": "M14 4h6v6M20 4l-7 7M10 20H4v-6m0 6 7-7",
    "copy": "M9 9h12v12H9zM5 15H3V3h12v2",
    "book": "M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1Zm0 0v14",
    "down": "M6 9l6 6 6-6",
}


def icon(key):
    return (f'<svg aria-hidden="true" viewBox="0 0 24 24" width="18" height="18" fill="none" '
            f'stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">'
            f'<path d="{PATHS[key]}"/></svg>')


def external(url, label):
    return f'<a href="{escape(url)}" rel="noreferrer">{escape(label)} {icon("out")}</a>'


def slots(entry):
    names = {SLOTS.get(item["slot"], "Other") for item in entry["manifest"]["contributes"]}
    return [name for name in [*SLOTS.values(), "Other"] if name in names]


def localize(entry, lang):
    card = entry["listing"]
    base = card["locales"].get(lang, card["locales"][card["defaultLocale"]])
    example = EXAMPLES.get(entry["digest"], {})
    return {**base, **example.get(lang, {}), "art": example.get("art", "other")}


def keywords(entry):
    manifest = entry["manifest"]
    values = [manifest["id"], manifest["version"], entry["namespace"], entry["listing"]["license"],
              *manifest["permissions"], *manifest["requires"]["features"]]
    for slot in slots(entry):
        values.extend((slot, RUSSIAN[slot]))
    for lang in ("en", "ru"):
        copy = localize(entry, lang)
        values.extend(copy.get(key, "") for key in ("name", "summary", "description", "example", "dataUse"))
    return escape(" ".join(values))


class Pages:
    def __init__(self, lang, entries, withdrawn):
        self.lang = lang
        self.entries = entries
        self.withdrawn = withdrawn
        self.assets = ("../" if lang == "ru" else "") + "assets/"

    def t(self, text):
        return RUSSIAN[text] if self.lang == "ru" else text

    def layout(self, title, description, body, filename="index.html"):
        t = self.t
        other = "en" if self.lang == "ru" else "ru"
        alternate = ("../" if other == "en" else "ru/") + filename
        langs = "".join(
            f'<span aria-current="true">{lang.upper()}</span>' if lang == self.lang else
            f'<a href="{alternate}" lang="{lang}" hreflang="{lang}" aria-label="{label}">{lang.upper()}</a>'
            for lang, label in (("en", "English"), ("ru", "Русский")))
        return f"""<!doctype html>
<html lang="{self.lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<meta name="theme-color" content="#101c25">
<title>{escape(title)}</title>
<meta name="description" content="{escape(description)}">
<link rel="alternate" hreflang="{other}" href="{alternate}">
<link rel="icon" href="{self.assets}zerus.svg">
<link rel="stylesheet" href="{self.assets}site.css">
<script src="{self.assets}site.js" defer></script>
</head>
<body>
<a class="skip" href="#main">{t("Skip to content")}</a>
<header><nav class="wrap">
<a class="brand" href="index.html"><img src="{self.assets}zerus.svg" width="36" height="36" alt="">Zerus</a>
<a class="current" href="index.html">{t("Catalog")}</a>
<a class="authors" href="{AUTHOR}">{icon("book")}{t("For authors")}{icon("out")}</a>
<div class="languages" role="group" aria-label="{t("Language")}">{icon("globe")}{langs}</div>
</nav></header>
<main id="main">{body}</main>
<footer><div class="wrap">
<span>{t("Zerus Extensions")}</span>
{external(AUTHOR, t("Author guide"))}
{external(REPO + "#submit-a-package", t("Submit an extension"))}
{external(REPO, "GitHub")}
</div></footer>
</body></html>
"""

    def install(self, entry):
        label = self.t("Install in Zerus")
        params = urlencode({"id": entry["manifest"]["id"], "digest": entry["digest"]})
        name = escape(localize(entry, self.lang)["name"])
        return (f'<a class="install" href="zerus://extension/install?{escape(params)}" '
                f'aria-label="{label} — {name}">{icon("install")}{label}</a>')

    def fallback(self):
        t = self.t
        return f"""<details class="manual" id="manual"><summary>{t("Zerus didn’t open?")}{icon("down")}</summary>
<p>{t(MANUAL)} {external(UPDATES, t("Update instructions"))}</p></details>"""

    def preview(self, copy, detail=False):
        art = copy["art"]
        if art == "other":
            return "" if detail else f'<div class="preview">{icon("other")}</div>'
        url = f"{self.assets}{art}.png"
        shot = f'<img src="{url}" alt="{escape(copy["alt"]) if detail else ""}" loading="lazy">'
        if not detail:
            return f'<div class="preview">{shot}</div>'
        t = self.t
        return f"""<figure><a class="preview" href="{url}" aria-label="{t("Enlarge screenshot")}">
{shot}<span>{icon("expand")}</span></a><figcaption>{t("Example in Zerus")}</figcaption></figure>
<dialog aria-label="{t("Example in Zerus")}"><button autofocus aria-label="{t("Close")}">{icon("close")}</button>{shot}</dialog>"""

    def card(self, entry):
        t = self.t
        copy = localize(entry, self.lang)
        key = entry["manifest"]["id"]
        categories = " ".join(name.replace(" ", "-") for name in slots(entry))
        return f"""<article data-search="{keywords(entry)}" data-slots="{categories}" class="{copy["art"]}">
{self.preview(copy)}
<div class="card-body">
<div class="identity"><span class="mark">{icon(copy["art"])}</span>
<div><h2><a href="{key}.html">{escape(copy["name"])}</a></h2>
<p class="meta">{key}</p></div><span class="version">v{escape(entry["manifest"]["version"])}</span></div>
<p class="summary">{escape(copy.get("summary", copy["description"]))}</p>
<div class="actions">{self.install(entry)}
<a class="details" href="{key}.html" aria-label="{t("Details")} — {escape(copy["name"])}">{t("Details")}{icon("right")}</a>
</div><p class="hint" role="status" hidden><a href="{key}.html#manual">{t("Zerus didn’t open?")}{icon("right")}</a></p>
</div></article>"""

    def catalog(self):
        t = self.t
        description = t("Add new views and metrics to your Zerus workspace.")
        available = {slot for entry in self.entries for slot in slots(entry)}
        filters = "".join(
            f'<button data-slot="{name.replace(" ", "-")}" aria-pressed="{str(name == "All").lower()}">{t(name)}</button>'
            for name in ["All", *SLOTS.values(), "Other"] if name == "All" or name in available)
        cards = "".join(self.card(entry) for entry in self.entries)
        if not cards:
            cards = f'<p>{t("No extensions are currently listed.")}</p>'
        body = f"""<div class="hero"><div class="wrap">
<h1>{t("Zerus Extensions")}</h1>
<p>{description}</p>
<div role="search" class="search" hidden>{icon("search")}
<input type="search" id="query" aria-keyshortcuts="/" aria-label="{t("Search extensions")}" placeholder="{t("Search by name, publisher or feature")}" maxlength="160" autocomplete="off" spellcheck="false">
<kbd aria-hidden="true">/</kbd><button aria-label="{t("Clear search")}" hidden>{icon("close")}</button>
</div></div></div>
<div class="wrap catalog">
<div class="tools" hidden><div class="filters" role="group" aria-label="{t("Filter by location")}">{filters}</div>
<output for="query" aria-live="polite"></output></div>
<div class="cards">{cards}</div>
<div id="empty" hidden><h2>{t("No matches")}</h2><p>{t("Try another search or clear the filters.")}</p>
<button>{t("Clear filters")}</button></div>
<div class="help"><p>{t(REVIEW)}</p>{self.fallback()}</div>
</div>"""
        return self.layout(t("Zerus Extensions"), description, body)

    def detail(self, entry):
        t = self.t
        card = entry["listing"]
        copy = localize(entry, self.lang)
        key, version = card["id"], card["version"]
        permissions = "".join(f"<li><code>{escape(p)}</code></li>" for p in entry["manifest"]["permissions"])
        notes = []
        for note in card["history"]:
            number = note["version"]
            marker = f' <em>{t("Withdrawn")}</em>' if (key, number) in self.withdrawn else ""
            text = copy.get("history", {}).get(number, note["summary"])
            notes.append(f'<li><strong>v{escape(number)}</strong>{marker}<p>{escape(text)}</p></li>')
        example = ""
        if "example" in copy:
            example = f'<section><h2>{t("How to use it")}</h2><p>{escape(copy["example"])}</p></section>'
        links = external(card["support"], t("Support"))
        if "homepage" in card:
            links += external(card["homepage"], t("Project"))
        body = f"""<div class="wrap detail {copy["art"]}">
<a class="back" href="index.html">{icon("back")}{t("Back to catalog")}</a>
<div class="columns">
<div class="text-column"><div class="intro">
<div class="identity"><span class="mark">{icon(copy["art"])}</span>
<div><h1>{escape(copy["name"])}</h1>
<p class="meta">{escape(entry["namespace"])} / v{escape(version)} / {", ".join(t(slot) for slot in slots(entry))}</p></div></div>
<p class="lead">{escape(copy["description"])}</p>
<div class="actions">{self.install(entry)}{self.fallback()}</div>
<p class="note">{t(REVIEW)}</p>
</div>
<div class="info">{example}
<section><h2>{t("Data and permissions")}</h2><p>{escape(copy["dataUse"])}</p>
<ul class="permissions">{permissions}</ul></section>
<section><h2>{t("Version history")}</h2><ul class="history">{"".join(notes)}</ul></section>
</div></div>
<div class="media-column">{self.preview(copy, detail=True)}
<section class="facts"><h2>{t("Package details")}</h2>
<dl><div><dt>{t("Package ID")}</dt><dd><code id="id">{key}</code>
<button class="copy" aria-label="{t("Copy ID")}" data-copied="{t("Copied")}" data-error="{t("Select and copy the ID manually.")}" hidden>{icon("copy")}</button></dd></div>
<div><dt>{t("Publisher")}</dt><dd>{escape(entry["namespace"])}</dd></div>
<div><dt>{t("Version")}</dt><dd>{escape(version)}</dd></div>
<div><dt>{t("License")}</dt><dd>{escape(card["license"])}</dd></div></dl>
<output aria-live="polite"></output>
<details><summary>{t("Install from a file")}{icon("down")}</summary>
<p>{t(IMPORT)}</p>
<a class="download" href="{self.assets}manifests/{entry["digest"]}.json" download="{key}-{escape(version)}.json">{t("Download package JSON")} {icon("install")}</a></details>
<details><summary>{t("Manifest SHA-256")}{icon("down")}</summary><code>{entry["digest"]}</code></details>
<div class="links">{links}</div></section></div>
</div></div>"""
        return self.layout(f'{copy["name"]} | {t("Zerus Extensions")}', copy["description"], body, key + ".html")


def build(source=ROOT.parent / "catalog.json", output=ROOT / "dist"):
    entries, withdrawn = selection(source)
    if output.is_symlink() or (output.exists() and not (output / ".nojekyll").is_file()):
        raise ValueError("expected a site build directory")
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        dest = Path(temp) / "web"
        assets = dest / "assets"
        assets.mkdir(parents=True)
        (dest / ".nojekyll").touch()
        names = {"site.css", "site.js", "zerus.svg", "modules.svg"}
        manifests = assets / "manifests"
        manifests.mkdir()
        for entry in entries:
            # selection() already verified every digest against these canonical bytes.
            (manifests / (entry["digest"] + ".json")).write_bytes(official.encoded(entry["manifest"])[:-1])
            if example := EXAMPLES.get(entry["digest"]):
                names.add(example["art"] + ".png")
        for name in sorted(names):
            src = ROOT / "assets" / name
            if src.is_symlink() or not src.is_file() or src.resolve().parent != ROOT / "assets":
                raise ValueError(f"expected regular local asset {name}")
            shutil.copyfile(src, assets / name)
        for lang in ("en", "ru"):
            pages = Pages(lang, entries, withdrawn)
            directory = dest if lang == "en" else dest / lang
            directory.mkdir(exist_ok=True)
            (directory / "index.html").write_text(pages.catalog(), encoding="utf-8")
            for entry in entries:
                (directory / (entry["manifest"]["id"] + ".html")).write_text(pages.detail(entry), encoding="utf-8")
        if output.exists():
            shutil.rmtree(output)
        dest.rename(output)


if __name__ == "__main__":
    build()
