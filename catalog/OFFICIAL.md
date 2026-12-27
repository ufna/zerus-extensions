# Reproduce the official desktop catalog

Use the tools in a trusted, clean checkout of main. For releases, source
the data from the exact clean main revision the operator reviewed. Keep
the source revisions with the build evidence. Never run code from a
publisher proposal. The exporter reads local files and uses the installed
CLI or the existing locked offline Cargo validators.

```sh
python3 -B catalog/official.py --hgs "$(command -v hgs)" \
  --check catalog.json
```

Omit `--check` to emit the complete file on stdout. Generate into a new
file, check the exit code and compare the bytes before replacing any
accepted copy. For a separate data repository pass `--source /path/to/catalog`.
Use an absolute trusted CLI executable with `--hgs`. The trusted tools
are `official.py`, `review.py`, `listing.py`, `publishers.py` and `release.py`.
The data tree contains `publishers.json`, `official-sources.lock` and each
selected namespace's `manifests`, `listings` and complete `releases` history.

## Select a reviewed release

1. Follow [publisher registration](PUBLISHERS.md) and obtain independent
   review of the exact proposal. A separate operator change owns the JSON
   selection in `official-sources.lock`. Publisher authority covers only
   the namespace or a single registry decision.
2. From the merged, reviewed revision, run
   `python3 -B catalog/official.py --pin kiln --hgs "$(command -v hgs)"`
   with the selected namespace and optional source directory. Verify
   the candidate against the approved release and listing changes.
   The command prints a candidate and changes no files.
3. Review the operator change to `sources`. Each item pins the latest
   release version, its exact review file SHA-256 and the whole-file
   SHA-256 of every active listing. The review file identifies the
   unsigned catalog. Even a listing-only edit requires a new selection.
   Keep earlier namespaces in the selection so their withdrawals remain
   visible. Frozen or retired publishers contribute only withdrawals.
4. Reproduce the snapshot and check the complete bytes in the build.
   A selected namespace with pending files or newer unselected material
   fails validation. Unselected namespaces contribute nothing.

The UTF-8 output has one trailing LF. Schema 1 has `entries` in package ID
order with `namespace`, canonical `manifest`, its native `digest` and the
complete reviewed `listing`. `withdrawn` contains `namespace`, `id`,
`version` and `digest`, ordered by ID and numeric version. The total limit
is 1 MiB, 64 namespaces, 256 offers and 512 withdrawals. Exceeding a
limit fails the export. There is no timestamp, download, signer or
publisher account data. Trust comes from the operator's reviewed source
and build. External signed distribution retains its [own checks](https://github.com/ufna/zerus/blob/main/catalog/PUBLISH.md).
