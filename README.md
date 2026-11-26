# Queens CB 5 DOT safety infrastructure analysis

This repository analyzes NYC Department of Transportation (DOT) safety infrastructure request outcomes for Queens Community Board 5 (Queens CB 5), using NYC Open Data sources for traffic signal and all-way stop studies, speed reducer requests, Accessible Pedestrian Signal (APS) installations, and injury and fatal crash records.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium  # only needed for export_map_png.py
```

## Reproduce current committed outputs

```bash
source .venv/bin/activate
python generate_charts.py
python generate_maps.py
# python scripts_validate_outputs.py  # pending re-baseline; see validator status below
python -m unittest discover -s tests
```

This path uses the committed `data_raw/` snapshot. Do not run `scripts_fetch_data.py` first unless you are intentionally refreshing source data.

> Validator status (November 8, 2026): `scripts_validate_outputs.py` exists only in `git stash@{0}` (June 25, 2026 WIP, untracked-files parent) and its pinned snapshot constants predate the current committed `data_raw/`. Until re-baselined, the canonical reproduce path is `generate_charts.py`, `generate_maps.py`, and `unittest`.

## Live data refresh

```bash
source .venv/bin/activate
python scripts_fetch_data.py
python generate_charts.py
python generate_maps.py
```

After a live refresh, review `data_raw/fetch_manifest.json`, `output/source_manifest.json`, raw row counts, generated tables, and public methodology text before replacing committed outputs. `scripts_validate_outputs.py` pins the committed snapshot, so its expected raw counts and layer counts require explicit review after refreshed data changes.

`generate_maps.py` also writes `output/source_manifest.json` and rebuilds both `output/data_bundle_v1.0.zip` and root `data_bundle_v1.0.zip`.
`scripts_validate_outputs.py` checks raw counts, input schemas, curated provenance, geocode-cache parity, map-layer counts, map point geometry, proximity/map-layer joins, chart and table artifacts, calculated rates and percentages, source labels, manifest hashes, and data-bundle contents.

## Data notes

- `output/data_cb5_signal_studies.csv` is a curated input covering January 7, 2020 through December 29, 2025 (519 unique records). Signal Studies lack a community-board field and source coordinates, so street-curated records were deduplicated (removing two duplicate `CQ21-0749` rows) and extended with 22 polygon-verified fourth-quarter 2025 intersections. `output/data_cb5_signal_studies_provenance.csv` checks every curated row against the committed citywide raw snapshot by `id` and `referencenumber`: 518 single matched rows and one deduplicated `CQ21-0749` record matching three identical raw rows (zero missing rows, zero curated duplicates).
- Signal-study outcomes use a three-way closed taxonomy: explicitly denied (`Study Request Denial`), explicitly approved (`Signal Approval`, `A/W Approval`, `Conditional Signal Appoval`, etc.), and completed without a public decision label (`Engineering Study Completed (Signals Engineering)`), which is reported separately rather than counted as a denial.
- SRTS and crash records are filtered against `data_raw/cb5_boundary.geojson` after source-specific prefilters.
- `output/geocode_cache_signal_studies.csv` is synchronized to the 452 closed non-APS signal-study records before map generation (442 geocoded, 10 unmatched). Rows that cannot be geocoded remain in the cache with blank coordinates instead of being silently dropped.
- `output/data_unmatched_signal_geocodes.csv` lists the ten closed non-APS signal-study rows that still lack an in-polygon local geocode.
- `output/source_manifest.json` records the build timestamp, analysis window, row counts, file hashes, source URLs, planned Socrata query parameters, and provenance metadata for the current local snapshot.
- `scripts_fetch_data.py` writes `data_raw/fetch_manifest.json` during live refreshes, recording source metadata, per-dataset fetch timestamps, query clauses, stable Socrata `$order` fields, pagination, row counts, and output paths.
- Current committed outputs use the 2020 through 2025 analysis window. Scripts compute the end year dynamically as the last complete calendar year.

## Live site

`main` is the active branch. GitHub Actions workflows are retired; publish updated artifacts through `electoralanalytics-site` (`npm run publish:project -- qcb5-dot-safety`) and deploy to `ea-server` via `bash scripts/deploy-vps.sh`.

## Key documentation

- `AGENTS.md`: project workflow and implementation notes for AI agents
- `REFERENCE_data_sources.md`: source datasets and endpoint usage
- `REFERENCE_data_dictionary.md`: fields and status definitions
- `REFERENCE_cb5_boundaries.md`: Queens CB 5 boundary and polygon-filtering notes
- `~/sites/electoralanalytics-site/docs/style/dataviz.md`: chart and map style rules
- `output/METHODOLOGY.md`: public-facing methodology and decision log with current validation notes
