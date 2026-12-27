# Write a package listing

Use the example below for a first release and see
[Batch Watch](kiln/listings/batch-watch.json) for a version history.
Put one UTF-8 JSON file in `catalog/NAMESPACE/listings/` for each active
package in the latest catalog. Remove only the first label from its ID
for the filename. For example, `trestle.team.desk` uses
`catalog/trestle/listings/team.desk.json`.

Keep the listing separate from the manifest, signed catalog and generated
review record. The listing helps a person choose a package. Only the
verified package determines its requirements and permissions.

## Describe what the user will see

Run `hgs extension describe` and match each contribution by its exact
`query`. Read `coverage` and `dataUse` before drafting the listing.
Older CLI versions may lack these fields. Check the [author guide](https://github.com/ufna/zerus/blob/main/docs/extension-author.md)
if a field is missing. The manifest value `scope: "selection"` alone
does not say which sessions are counted.

* Overview totals cover all computers. A session can lack current data
  when its computer's status feed is stale. An idle session on a current
  connection still has a status.
* A Sessions view respects existing filters. It can narrow the visible
  list without changing the underlying sessions.
* Team phase progress requires the Teams preview and a complete selected phase. It includes accepted, remaining and cancelled counts without task text.
* Inspector results describe one session. A bounded Activity window
  does not guarantee coverage of a specific time range.

For example, a package with `overview.attention/1` and
`overview.offline/1` could use the following listing. Replace the
illustrative identity, license and support link with verified values.

```json
{
  "schema": 1,
  "id": "ember.watch",
  "version": "1.0.0",
  "defaultLocale": "en",
  "locales": {
    "en": {
      "name": "Shift Watch",
      "description": "Overview shows two totals across all computers. See how many sessions need attention and how many lack a current status.",
      "dataUse": "Zerus counts sessions by attention and by the freshness of the computer's status feed."
    }
  },
  "license": "MIT",
  "support": "https://example.test/support",
  "history": [{"version": "1.0.0", "summary": "Show two Overview counts."}]
}
```

## Listing fields

| Field | What to provide |
| --- | --- |
| `schema`, `id`, `version` | Integer 1, the full package ID and its exact active package version. |
| `defaultLocale`, `locales` | A default key and 1 to 8 translations. Use a lowercase two- or three-letter language, an optional title-case script and optional uppercase two-letter region. Examples include `en`, `pt-BR` and `zh-Hans`. |
| Each translation | `name` up to 64 characters, `description` up to 320 and `dataUse` up to 240. Say where the result appears and which data Zerus displays. |
| `license` | A single license identifier such as `MIT`, `0BSD` or `Apache-2.0`, up to 64 characters. Reviewers check the actual license. The tool checks its spelling pattern only. License expressions are unsupported. |
| `support`, optional `homepage` | HTTPS links to a public support channel and project page. Keep private contact details out of the listing. |
| `history` | 1 to 16 entries, newest first. Each has a package `version` and a `summary` up to 240 characters. |
| Optional `screenshots` | Up to three distinct links. Each entry has a `url` ending in `.png`, `.jpg`, `.jpeg` or `.webp` and an `alt` description up to 160 characters. Use synthetic data. |

Use one printable plain-text line per text field. Omit surrounding
whitespace, markup and embedded links. Put links only in designated URL
fields. Use up to 256 ASCII characters, lowercase `https://`, a lowercase
dotted domain and simple path segments made of letters, digits or
`._~-`. Omit credentials, ports, IP addresses, encoded domains, dot
segments, percent escapes, queries and fragments. Omit unused optional
fields. Extra keys and nulls fail validation.

Reviewers should compare all translations with the reproduced grants and
confirm the destination and content of each link independently. Validation
never fetches a link. Display descriptions as text, disable automatic
linking and never load remote images automatically.

When updating a package, change `version` and prepend its release note.
Keep versions strictly descending. Drop the oldest note when adding a
seventeenth. When withdrawing an older version, retain the current card
for any newer active offer. Remove the card if the package leaves the
active catalog. Preserve the release history and withdrawal records.

Run the [offline review](README.md#review-a-submission) from the root of
your trusted checkout to check the listings alongside the catalog.

```sh
python3 -B catalog/review.py --audit --hgs "$(command -v hgs)"
```
