# Queens CB 5 DOT safety: AGENTS.md

**Slug:** `qcb5-dot-safety` · **Layout:** `analysis` · **Docs:** `README.md`

Outcome analysis of NYC DOT safety infrastructure requests in Queens CB 5 (signals, speed reducers, crashes).

## Data and invariants

- **NYC Open Data:** Signal studies `(w76s-c5u4)`, SRTS `(9n6h-pt9g)`, APS installed `(de3m-c5p4)`, crashes `(h9gi-nx95)`.
- Signal studies use three closed outcome categories: `denied` (explicit denial), `approved` (explicit approval), and `completed_no_decision` (`Engineering Study Completed (Signals Engineering)` without approval or denial language). Do not fold neutral Signals Engineering closures into denials.
- The Queens CB 5 polygon (`data_raw/cb5_boundary.geojson`) is the sole geographic authority for coordinate-bearing layers. Reproduce outputs from committed `data_raw/` before changing methodology.

## Pipeline

```bash
.venv/bin/python generate_charts.py && .venv/bin/python generate_maps.py
.venv/bin/python scripts_build_curated_provenance.py
.venv/bin/python scripts_build_manifest.py
.venv/bin/python -m unittest discover -s tests
```

Note: `scripts_validate_outputs.py` is currently saved in `git stash` (`stash@{0}`, untracked-files parent `stash@{0}^3`). Do not pop it expecting a green run because its pinned counts predate the current committed `data_raw/` snapshot. See `README.md` for details.
