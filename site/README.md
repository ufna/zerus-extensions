# Zerus Extensions website

From the repository root, run `python3 -B site/build.py` on a trusted checkout.
Publish only `site/dist/`. The builder uses the Python standard library.
Preview with `python3 -m http.server 8000 --bind 127.0.0.1 --directory site/dist`.

## Selection and install links

The source is the repository's reviewed `catalog.json`. Build only from trusted
source. The builder reuses the repository listing validator and manifest encoding.
It checks each selected digest and rejects duplicate IDs or withdrawn offers.
These checks do not replace catalog review or desktop verification.

Each package has an English `<id>.html` and a Russian `ru/<id>.html`. Search
and location filters run locally. The pages, screenshots, manual instructions
and links also work with JavaScript disabled. The browser hands off only the ID
and manifest digest to Zerus. A recent Dev build with extension links must
open the review. The person checks permissions, installs and enables the package.
The site cannot detect installation.

Website text and local screenshots in `content.py` are pinned to specific
manifest digests. For new releases, review the description, translations,
usage example, alt text and screenshots before adding the new digest. Otherwise
the website uses the validated listing, its default locale where necessary and
a generic icon. Listing screenshot URLs are never fetched or embedded.
Fleet Pulse's original listing predates its clarified all-computers scope.
The site follows the Zerus Overview component and the coverage guidance in
[`LISTINGS.md`](../catalog/LISTINGS.md).

## Verification

Run the standard-library tests from the repository root.

```sh
python3 -B site/test_build.py
```

For browser checks, make Playwright and its Chromium browser available to Node.
The optional output directory receives desktop and phone screenshots. Tests
intercept network requests and check the exact install addresses without
launching a desktop app.

```sh
python3 -B site/build.py
node site/test-browser.cjs
```

## Updating preview images

The optional capture tool uses a trusted Zerus desktop source checkout with
the client's locked dependencies installed. It builds a temporary Vite fixture
with the actual package reader, Overview metrics, inspector cards and Zerus
Dark skin. All sessions, plan counts and activity events are synthetic. The
fixture mocks IPC and uses an isolated Playwright context. It writes the three
Kiln PNGs under `site/assets/`. Inspect the results before rebuilding.
The Zerus symbol comes from the desktop's MIT-licensed tray artwork.

```sh
node site/sandbox/capture.cjs /path/to/zerus/client
```

## Installing ahead of the bundled selection

Each detail page offers the selected data manifest for a manual file import.
The SHA-256 of the entire file matches its manifest digest. New builds omit
withdrawn offers and their files. Previously saved files can be stale.
A user should check the live listing and compare the ID, version, digest and
permissions in Zerus before confirming. The native API compatibility check
and existing publisher-key rules still apply. The file receives no authority
from its name. No executable modules or remote sources are included.
