"""Standard-library checks for the public website builder."""

from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from build import build


def sample():
    manifest = {
        "schema": 1, "id": "ember.review", "version": "1.0.0",
        "requires": {"extensions": 1, "features": ["overview.metric/1", "overview.active/1"]},
        "contributes": [{"id": "active", "slot": "overview.metric/1",
                         "query": "overview.active/1", "scope": "selection"}],
        "permissions": ["overview.active.read/1"],
    }
    digest = sha256(json.dumps(manifest, separators=(",", ":")).encode()).hexdigest()
    listing = {
        "schema": 1, "id": "ember.review", "version": "1.0.0", "defaultLocale": "en",
        "locales": {"en": {"name": 'A "name" & more', "description": "Count active sessions.",
                           "dataUse": "One number."}},
        "license": "MIT", "support": "https://example.test/help",
        "history": [{"version": "1.0.0", "summary": "First release."}],
        "screenshots": [{"url": "https://images.example.test/photo.png", "alt": "Remote image"}],
    }
    return {"namespace": "ember", "manifest": manifest, "digest": digest, "listing": listing}


class WebsiteTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.source = Path(scratch.name) / "catalog.json"
        self.directory = Path(scratch.name) / "dist"

    def render(self, entries, withdrawn=()):
        self.source.write_text(json.dumps({"schema": 1, "entries": entries, "withdrawn": withdrawn}))
        build(self.source, self.directory)
        return {p.relative_to(self.directory).as_posix(): p.read_bytes()
                for p in self.directory.rglob("*") if p.is_file()}

    def test_relative_pages_exact_links_and_no_remote_media(self):
        entry = sample()
        first = self.render([entry])
        self.assertEqual(first, self.render([entry]))
        for prefix in ("", "ru/"):
            for name in ("index.html", "ember.review.html"):
                html = first[prefix + name].decode()
                self.assertIn("A &quot;name&quot; &amp; more", html)
                self.assertIn("zerus://extension/install?id=ember.review&amp;digest=" + entry["digest"], html)
                self.assertNotIn("images.example.test", html)
                self.assertNotIn('src="/', html)
                self.assertIn("img-src 'self'", html)
        self.assertFalse(any(name.endswith(".png") for name in first))

    def test_download_is_exact_and_disappears_on_withdrawal(self):
        entry = sample()
        files = self.render([entry])
        path = "assets/manifests/" + entry["digest"] + ".json"
        self.assertEqual(sha256(files[path]).hexdigest(), entry["digest"])
        self.assertEqual(json.loads(files[path]), entry["manifest"])
        for lang, base in (("", ""), ("ru/", "../")):
            page = files[lang + "ember.review.html"].decode()
            self.assertIn('href="' + base + path + '" download="ember.review-1.0.0.json"', page)
        self.assertNotIn(path, self.render([], [{"id": "ember.review", "version": "1.0.0",
                                              "digest": entry["digest"], "namespace": "ember"}]))

    def test_withdrawal_clears_old_output(self):
        entry = sample()
        self.render([entry])
        withdrawn = [{"id": "ember.review", "version": "1.0.0", "digest": entry["digest"], "namespace": "ember"}]
        with self.assertRaises(ValueError):
            self.render([entry], withdrawn)
        files = self.render([], withdrawn)
        self.assertNotIn("ember.review.html", files)
        self.assertNotIn("ru/ember.review.html", files)
        self.assertNotIn(b"zerus://", files["index.html"])

    def test_reject_unsafe_or_mismatched_selection(self):
        for part, field, value in [
            ("listing", "support", "javascript:alert(1)"),
            ("listing", "id", "ember.other"),
            ("manifest", "version", "1.0.1"),
            ("manifest", "id", "../../index"),
        ]:
            with self.subTest(field=field, part=part), self.assertRaises(ValueError):
                entry = sample()
                entry[part][field] = value
                self.render([entry])
        entry = sample()
        entry["listing"]["locales"]["en"]["description"] = '<img src="foo.png">'
        with self.assertRaises(ValueError):
            self.render([entry])
        with self.assertRaises(ValueError):
            self.render([sample(), sample()])

    def test_duplicate_keys(self):
        self.source.write_text('{"schema":1,"entries":[],"entries":[],"withdrawn":[]}')
        with self.assertRaises(ValueError):
            build(self.source, self.directory)


if __name__ == "__main__":
    unittest.main()
