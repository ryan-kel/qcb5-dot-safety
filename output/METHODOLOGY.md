# Methodology and decision log

## Queens CB 5 DOT safety infrastructure request analysis

**Analysis period:** 2020 through 2025 | **Committed raw snapshot:** October 9, 2026 | **Geography:** Queens CB 5 (Community District 405)

> **Data and scope note:** Generated CSV tables and map layer exports in `output/` are the authoritative source for all counts on this page. Every row of the 519-record curated Queens CB 5 signal-study input (`output/data_cb5_signal_studies.csv`, spanning January 7, 2020 through December 29, 2025) matches the committed citywide raw snapshot (`data_raw/signal_studies_citywide.csv`), after removing two duplicate rows for `CQ21-0749` and adding 22 polygon-verified fourth-quarter 2025 records. Ten closed non-APS signal-study records lack an in-polygon local geocode (`output/data_unmatched_signal_geocodes.csv`) and are excluded from map layers and crash-proximity statistics until manually geocoded.

---

## 1. Data sources

The committed raw CSV snapshot was fetched in October 2026 (with crashes updated September 2026) using `scripts_fetch_data.py`. Re-fetching live New York City Open Data endpoints can shift counts as city agencies update historical records.

| Dataset | Endpoint ID | File | Records | Date range |
|---------|-------------|------|---------|------------|
| Signal Studies | `(w76s-c5u4)` | `data_raw/signal_studies_citywide.csv` | 76,748 | 1996 to 2026 |
| Speed Reducer Tracking System | `(9n6h-pt9g)` | `data_raw/srts_citywide.csv` | 60,937 | 1990 to 2026 |
| Motor Vehicle Collisions | `(h9gi-nx95)` | `data_raw/crashes_queens_2020plus.csv` | 9,967 | 2020 to 2026 (bounding-box injury and fatal candidates; 4,274 inside Queens CB 5 polygon for 2020 to 2025) |
| APS Installed Locations | `(de3m-c5p4)` | `data_raw/aps_installed_citywide.csv` | 4,404 | 2010 to 2026 installed inventory |
| Queens CB 5 Signal Studies | Curated | `output/data_cb5_signal_studies.csv` | 519 | January 7, 2020 to December 29, 2025 |

Because DOT Signal Studies lack both coordinates and a community-board field, `output/data_cb5_signal_studies.csv` is maintained as a curated input rather than regenerated blindly from borough text alone. The row-level provenance table (`output/data_cb5_signal_studies_provenance.csv`) reconciles every curated row against the committed citywide raw snapshot by `id` and `referencenumber`: 518 rows match a unique raw record, and one deduplicated row (`CQ21-0749`) corresponds to three identical rows in the raw citywide export, with zero unmatched rows and zero curated duplicates.

### 1.1 Analysis time window

All primary charts, maps, and statistical tests cover the six complete calendar years from 2020 through 2025. Queens CB 5 signal-study records begin in January 2020, so anchoring every dataset to 2020 through 2025 keeps district and citywide comparisons aligned on the same calendar period. Partial 2026 records are excluded so incomplete calendar years do not distort annual counts or rates. Scripts compute the end year dynamically as the last complete calendar year (`date.today().year - 1`). Companion z-series charts provide historical context across each dataset's full available span through 2025 and carry explicit year labels rather than vague range titles.

---

## 2. Outcome classification

### 2.1 Signal studies

Public DOT signal-study records cannot be forced cleanly into a binary approve-or-deny split. In `statusdescription`, the Department of Transportation (DOT) closes Leading Pedestrian Interval (LPI), Left Turn Arrow/Signal, and many Traffic Signal studies under `Engineering Study Completed (Signals Engineering)` without stating approval or denial in the status column. Citywide `findings` text confirms that this neutral closure label covers both approved and denied studies. This analysis therefore classifies signal-study records into four mutually exclusive categories:

| Outcome | Classification rule | Included in explicit denial rate? |
|---------|---------------------|-----------------------------------|
| **Explicitly denied** | `statusdescription` contains `denial` (such as `Study Request Denial`) | Yes |
| **Explicitly approved** | `statusdescription` contains `approval`, `appoval` (DOT spelling variant in `Conditional Signal Appoval`), `approved`, `aps installed`, `aps ranking`, or `aps design` | Yes |
| **Completed (no public decision label)** | `statusdescription` contains `engineering study completed` without explicit approval or denial language | No (reported separately) |
| **Pending** | Open, on-hold, forwarded, or other unresolved statuses | No |

Explicit denial and approval rates use only records with an explicit public decision (`explicitly denied + explicitly approved`). Neutral Signals Engineering closures (`completed_no_decision`) are reported separately across charts, tables, and the interactive map so readers see both the explicit decision rate and the volume of closed studies lacking a public decision label. This separation is an analytic classification grounded in DOT's own status text, not a claim about internal agency determinations.

### 2.2 Speed bumps (SRTS)

Speed Reducer Tracking System (SRTS) outcomes come directly from `segmentstatusdescription`, which is binary for resolved studies: `Not Feasible` maps to denied and `Feasible` maps to approved. Unresolved or pending rows are excluded from denial-rate denominators.

---

## 3. Exclusions and normalizations

### 3.1 Accessible Pedestrian Signals (APS)

Accessible Pedestrian Signals are excluded from all discretionary denial-rate calculations. DOT installs APS devices under a separate programmatic accessibility schedule tracked in `de3m-c5p4` (March 2022 remedial order), which is not comparable to discretionary traffic-signal, stop-sign, or speed-bump evaluations. APS requests remain visible in total request-volume charts (`chart_01a_request_volume_by_type.png` and `chart_01c_cb5_requests_by_type.png`) with hatched styling and an explanatory legend, and installed APS locations appear as a dedicated layer on the interactive map.

### 3.2 Borough normalization

The raw `borough` column in citywide Signal Studies contains inconsistent codes (`QK`, `MB`, `9`), multi-borough tags (`All Boroughs`, `S/Q`), and blank entries. Records outside the five standard borough names are grouped as `Unknown` in borough-level summaries (29 records in 2020 through 2025, or 0.15 percent of citywide requests).

### 3.3 SRTS temporal alignment

In the interactive map and crash-proximity pipeline (`generate_maps.py`), resolved Queens CB 5 SRTS records are restricted to 2020 through 2025 so every spatial layer shares the exact crash window (excluding 1,706 pre-2020 records from the 2,142 polygon-verified historical total, leaving 436 records). Chart 15 (`chart_15_srts_funnel.png`) examines the complete installation lifecycle across all available years (1999 through 2025) via the shared `_load_cb5_srts_full()` loader.

---

## 4. Queens CB 5 geographic identification

Every coordinate-bearing dataset uses the official Queens Community District 405 boundary polygon (`data_raw/cb5_boundary.geojson`, 51 vertices, sourced from NYC Department of City Planning via `nycehs/NYC_geography`) tested with Shapely prepared geometry.

1. **Signal studies:** Because `w76s-c5u4` carries neither coordinates nor community-board codes, the pipeline reads `output/data_cb5_signal_studies.csv` (519 unique records spanning January 7, 2020 through December 29, 2025). Existing street-curated records were deduplicated and extended with 22 fourth-quarter 2025 Queens records whose intersections geocode inside the Queens CB 5 polygon. See `REFERENCE_cb5_boundaries.md` for boundary notes.
2. **Speed bumps (SRTS):** Records must satisfy both `cb = '405'` and a point-in-polygon check on `(fromlongitude, fromlatitude)` against `data_raw/cb5_boundary.geojson`. The polygon is the sole geographic authority: across all years, 2,170 resolved `cb=405` SRTS records narrow to 2,142 retained in-polygon records (28 resolved records excluded outside the boundary), and 436 resolved records fall inside 2020 through 2025. Earlier cross-street name exclusions were retired after audit showed they dropped 67 valid Maspeth records inside the polygon.
3. **Motor vehicle collisions:** Raw bounding-box candidates (`data_raw/crashes_queens_2020plus.csv`, fetched with `number_of_persons_injured > 0 OR number_of_persons_killed > 0`) are filtered strictly by point-in-polygon test against `data_raw/cb5_boundary.geojson`, excluding rows without valid coordinates. Between 2020 and 2025, exactly 4,274 injury or fatal crashes fall inside Queens CB 5.

---

## 5. Part 1 charts: request volume and outcomes

Part 1 (`generate_charts.py`) measures request volume and explicit DOT outcome rates for Queens CB 5 alongside citywide baselines.

### Chart 01, 01a, 01b, and 01c: signal study volume and composition

Citywide signal-study volume totals 19,047 requests across 2020 through 2025 (`chart_01_request_volume_by_borough.png`), led by Queens with 6,874 requests. Inside Queens CB 5 (`chart_01a_request_volume_by_type.png` and `chart_01c_cb5_requests_by_type.png`), residents and officials filed 519 signal-study requests: 182 Traffic Signal, 176 All-Way Stop, 65 Accessible Pedestrian Signal, 54 Leading Pedestrian Interval, 37 Left Turn Arrow/Signal, and five other requests. Request volume peaked in 2022 both in Queens and citywide (`chart_01b_requests_by_year.png`), while companion z-series charts (`chart_01z_request_volume_full.png` and `chart_01bz_requests_by_year_full.png`) trace the full 1996 through 2025 record.

### Chart 01d and 01e: Queens CB 5 outcomes

Chart 01d (`chart_01d_denied_vs_approved.png`) plots all three closed non-APS signal-study categories in Queens CB 5 for 2020 through 2025 (`table_01d_denied_vs_approved.csv`): 233 explicitly denied, 40 explicitly approved, and 179 completed without a public decision label (with two additional requests pending). Among the 273 signal studies carrying an explicit public decision, 85.3 percent were denied and 14.7 percent were approved. Chart 01e (`chart_01e_speed_bump_outcomes.png`) shows speed-bump outcomes over the same period: 430 denied (`Not Feasible`, 98.6 percent) and six approved (`Feasible`, 1.4 percent) out of 436 resolved requests.

### Chart 02: explicit denial rates by borough

Chart 02 (`chart_02_denial_rates_by_borough.png` and `table_02_denial_rates_by_borough.csv`) compares explicit signal-study denial rates across the five boroughs (9,060 citywide explicit decisions, excluding APS and 7,870 unlabeled Signals Engineering closures). Explicit denial rates exceed two-thirds in every borough, led by Staten Island (87.1 percent) and Queens (81.5 percent), followed by Manhattan (73.2 percent), Brooklyn (72.6 percent), and the Bronx (66.0 percent), against a citywide explicit denial rate of 77.8 percent. Queens CB 5's 85.3 percent explicit denial rate sits 7.5 percentage points above the citywide average and 3.8 percentage points above Queens overall.

### Charts 03a through 03d: year-over-year trends

Charts 03a through 03d (`chart_03a_signal_volume.png`, `chart_03b_signal_denial_rates.png`, `chart_03c_srts_volume.png`, and `chart_03d_srts_denial_rates.png`) separate request volume from annual denial rates across 2020 through 2025. Queens CB 5's explicit signal-study denial rate ranged from 72.7 percent in 2021 to 100.0 percent in 2025 (38 explicit denials and zero explicit approvals, alongside 27 unlabeled Signals Engineering closures), while the citywide explicit denial rate rose from 67.0 percent in 2021 to 89.6 percent in 2025 (`table_03_year_over_year_trends_signal.csv`). Speed-bump denial rates climbed to 100.0 percent in Queens CB 5 in 2024 and 2025. Chart 03z (`chart_03z_year_over_year_full.png`) provides historical context back to 1999 for SRTS.

### Chart 04: explicit denial rates by request type

Chart 04 (`chart_04_denial_rates_by_request_type.png` and `table_04_denial_rates_by_type.csv`) compares Queens CB 5 and citywide explicit denial rates across request types for 2020 through 2025. For Traffic Signals, Queens CB 5's explicit denial rate is 82.3 percent (96 explicit decisions; 86 additional studies completed without a public label) compared with 77.9 percent citywide (3,743 explicit decisions; 5,577 unlabeled). For All-Way Stops, Queens CB 5's denial rate is 86.9 percent (176 decisions) compared with 78.4 percent citywide (5,162 decisions). For Speed Bumps, Queens CB 5 is denied at 98.6 percent (436 decisions) compared with 94.4 percent citywide (15,735 decisions). Left Turn Arrow/Signal (37 Queens CB 5; 1,271 citywide) and Leading Pedestrian Interval (54 Queens CB 5; 930 citywide) carry zero explicit public approvals or denials in 2020 through 2025 because DOT closes those categories exclusively under `Engineering Study Completed (Signals Engineering)`; they are reported as unlabeled closures rather than fabricated 100 percent denials.

### Charts 05a through 05c: speed bump analysis

Charts 05a through 05c (`chart_05a_queens_cb_denial_rates.png`, `chart_05b_denial_reasons.png`, and `chart_05c_denial_reasons_by_year.png`) examine Queens CB 5 speed-bump denials across 2020 through 2025 (n=430 denials). Measured radar speed below 30 mph (`Speed < 30 mph`) accounts for 84.7 percent of denials (364 of 430), followed by Other (19), Not Specified (17), Near Speed Camera (16), Street Too Short (11), and Driveways (3). The `Speed < 30 mph` criterion reflects DOT's measured 85th-percentile radar travel speed threshold of 30 mph, not New York City's 25 mph default posted speed limit. Chart 05z (`chart_05z_speed_bump_full.png`) provides full 1999 through 2025 context.

### Charts 06 and 07: repeated denials

Chart 06 (`chart_06_most_denied_intersections.png` and `table_06_most_denied_intersections.csv`) ranks intersections by explicit signal-study denials after collapsing duplicate DOT external reference numbers (`_dedup_signal_studies`) and sorting canonical NYC DCP LION-aligned street pairs (`street_norm.py`). Separating neutral Signals Engineering closures from explicit denials removes earlier inflated counts on signalized arterials: across explicit denials in 2020 through 2025, ten Queens CB 5 intersections share the high mark of two separate explicit denials each, including `57 Rd & 61 St`, `60 Rd & 69 St`, `81 St & Myrtle Ave`, `68 Rd & 79 St`, and `76 St & Eliot Ave`. Chart 07 (`chart_07_most_denied_streets_speed_bumps.png`) ranks streets by denied speed-bump segments (n=430 denials), led by Otto Rd, Myrtle Ave, and Woodward Ave with 14 segment denials each.

### Charts 08a, 08b, 12, and 14: crash baseline, request mix, and APS inventory

Charts 08a and 08b (`chart_08a_crash_count.png` and `chart_08b_crash_injuries.png`) map the 4,274 injury and fatal crashes inside Queens CB 5 from 2020 through 2025 after canonical street normalization via `street_norm.py`. All 5,229 plotted map points fall inside or within 50 meters of the official NYC DCP `BoroCD 405` polygon, with zero out-of-district outliers. Chart 12 (`chart_12_request_types_distribution.png` and `table_12_request_type_mix.csv`) shows that Queens CB 5's non-APS request mix (n=885 combined signal and SRTS requests) closely tracks citywide demand (n=32,606): speed bumps represent 49.3 percent in Queens CB 5 and 48.3 percent citywide, while Traffic Signals (20.6 percent), All-Way Stops (19.9 percent), LPIs (6.1 percent), and Left Turn signals (4.2 percent) make up the balance. Chart 14 (`chart_14_aps_installed_by_year.png` and `table_14_aps_installed_by_year.csv`) tracks APS installations separately using `de3m-c5p4`.

---

## 6. Part 2 analysis: geocoding, crash proximity, and delivery

Part 2 (`generate_maps.py`) geocodes closed non-APS signal studies, counts nearby injury and fatal crashes within 150 meters, tests group differences, and tracks installation delivery.

### 6.1 Local three-tier geocoding

Because `w76s-c5u4` omits coordinates, closed non-APS signal studies (452 records: 233 explicitly denied, 40 explicitly approved, and 179 completed without a public label) are geocoded locally without external APIs:

| Tier | Method | Coverage |
|------|--------|----------|
| 1 | Crash intersection median `(on_street_name, off_street_name)` | 62.2% (281) |
| 2 | SRTS segment endpoint coordinates inside Queens CB 5 polygon | 27.2% (123) |
| 3 | Linear street-line intersection validated inside Queens CB 5 polygon | 8.2% (37) |
| Manual | Reviewed local coordinate override (`CQ21-0722`) | 0.2% (1) |
| Unmatched | No in-polygon local match (`output/data_unmatched_signal_geocodes.csv`) | 2.2% (10) |
| **Total** | **Closed non-APS signal studies (2020 to 2025)** | **97.8% geocoded (442/452)** |

Normalized street names are matched in both street-pair orderings and cached in `output/geocode_cache_signal_studies.csv`. The ten unmatched rows remain explicit blank-coordinate records in `output/data_unmatched_signal_geocodes.csv` and do not enter map layers or crash-proximity statistics.

### 6.2 Crash proximity and Mann-Whitney U tests

For every geocoded request, the pipeline counts injury or fatal crashes (`number_of_persons_injured > 0 OR number_of_persons_killed > 0`) within a 150-meter Haversine radius (approximately 1.5 city blocks, matching NYC Vision Zero corridor conventions). Group distributions are compared with two-sided Mann-Whitney U tests using normal approximation with tied-rank variance correction (`_mann_whitney_u` in `generate_maps.py`).

Separating neutral Signals Engineering closures from explicit denials reverses the confounded headline reported in earlier drafts (`table_09b_aggregate_comparison.csv` and `chart_09_crash_proximity_analysis.png`):

| Dataset | Outcome group | N | Median crashes (150m) | Mean crashes (150m) | Median injuries (150m) | Median ped. injuries (150m) | Mann-Whitney p-value (crashes) |
|---------|---------------|---|----------------------|--------------------|-----------------------|----------------------------|-------------------------------|
| Signal Studies | Explicitly denied | 229 | 10.0 | 12.8 | 11.0 | 2.0 | 0.913954 |
| Signal Studies | Explicitly approved | 40 | 10.0 | 12.3 | 11.0 | 2.0 | 0.913954 |
| Signal Studies | Completed (no public label) | 173 | 28.0 | 33.8 | 36.0 | 5.0 | < 0.0001 (0.000000) |
| SRTS | Denied (`Not Feasible`) | 430 | 12.0 | 15.6 | 14.5 | 2.0 | 0.464641 |
| SRTS | Approved (`Feasible`) | 6 | 8.0 | 10.7 | 10.5 | 2.0 | 0.464641 |

Within the geocoded signal-study subset, explicitly denied intersections (`n=229`) and explicitly approved intersections (`n=40`) have identical median nearby crash exposure (10.0 crashes, 11.0 injuries, and 2.0 pedestrian injuries within 150 meters; Mann-Whitney p=0.913954). Stratified checks by request type show the same null pattern: explicitly denied and approved Traffic Signals record medians of 12.0 and 10.0 crashes (p=0.147630), while explicitly denied and approved All-Way Stops record medians of 8.0 and 10.0 crashes (p=0.538675). By contrast, the 173 intersections closed under `Engineering Study Completed (Signals Engineering)` sit along high-volume signalized arterials (LPI, Left Turn, and corridor signal reviews) and register a median of 28.0 nearby crashes (p < 0.0001 compared with approved locations). Earlier drafts that lumped those 173 arterial closures into denials generated an artificial crash-proximity gap. Neither result proves causation or shows DOT intent, and p-values are not the probability that a pattern is due to chance. For speed bumps (`chart_09a_srts_crash_proximity.png`), denied blocks have a median of 12.0 nearby crashes compared with 8.0 for approved blocks (p=0.464641), consistent with DOT's primary reliance on 85th-percentile radar speed rather than nearby crash totals.

### 6.3 Top 15 explicitly denied intersections by nearby crashes

Charts 09b and 09c (`chart_09b_denied_locations_crash_ranking.png` and `chart_09c_denied_locations_injury_ranking.png`) and `table_09c_top_denied_by_crashes.csv` rank unique explicitly denied signal-study intersections after name normalization and 150-meter greedy spatial deduplication (`_spatial_dedup`). SRTS segments are excluded because block-level coordinates create overlapping 150-meter pools. Across explicit denials in 2020 through 2025, `Hamilton Pl & Perry Ave` (`CQ22-1495`, All-Way Stop) ranks first with 65 crashes and 95 injuries within 150 meters, followed by `69 Ave & Onderdonk Ave` (`CQ24-2047`, 60 crashes, 69 injuries, 15 pedestrian injuries, and one fatality), `Cypress Ave & Vermont Pl` (`CQ22-1132`, 59 crashes and 85 injuries), `81 Rd & Myrtle Ave` (`CQ22-0218`, 54 crashes and 79 injuries), and `Cypress Ave & Putnam Ave` (`CQ25-0172`, 52 crashes and 56 injuries). Four of the top 15 explicitly denied intersections recorded a traffic fatality within 150 meters during 2020 through 2025 (`69 Ave & Onderdonk Ave`, `Myrtle Ave & Summerfield St`, `60 Dr & 69 St`, and `65 Pl & Jay Ave`).

### 6.4 SRTS post-approval delivery funnel

Chart 15 (`chart_15_srts_funnel.png` and `table_15_srts_funnel.csv`) tracks all 255 Queens CB 5 speed-bump approvals (`Feasible`) across 1999 through 2025. Confirmed Installed stands at 110 (43.1 percent), Cancelled/Rejected stands at 134 (52.5 percent), Closed Without Install stands at 1 (0.4 percent), and Still Waiting stands at 10 (3.9 percent). More speed-bump approvals were cancelled after the fact (134) than actually installed (110), based directly on DOT's `projectstatus` and `installationdate` fields.

---

## 7. Interactive map and before-after analysis

The canonical explorer (`output/map_02_interactive_explorer.html`, loading external versioned `output/map_data.json`) uses CARTO light and dark tiles synchronized with the Electoral Analytics theme, verified SHA-384 CDN integrity hashes, and a collapsible control rail.

### 7.1 Map layers and CSV exports

| Layer | Default | Rows | Export file |
|-------|---------|------|-------------|
| Injury Crashes | ON | 4,274 | `map_layer_crashes.csv` |
| Denied Signal Studies | ON | 229 | `map_layer_denied_signals.csv` |
| Approved Signal Studies | ON | 40 | `map_layer_approved_signals.csv` |
| Completed Signal Studies (No Public Label) | ON | 173 | `map_layer_completed_signals.csv` |
| Denied Speed Bumps | ON | 430 | `map_layer_denied_speed_bumps.csv` |
| Approved Speed Bumps | ON | 6 | `map_layer_approved_speed_bumps.csv` |
| APS Installed | OFF | 77 | `map_layer_aps_installed.csv` |
| Top 15 Denied Spotlight | OFF | 15 | `map_layer_top15_denied.csv` |
| DOT Before-After Installations | OFF | 15 | `table_before_after_installed.csv` |

### 7.2 Before-after installed crash comparison

Fifteen of the 40 approved non-APS signal-study intersections carry a confirmed installation date (`aw_installdate` or `signalinstalldate`), while 25 of 40 have no installation date recorded. Among confirmed installations, request-to-install wait times span 56 to 958 days (median 300 days). For each installed site, the pipeline compares injury and fatal crashes within 150 meters across symmetric before and after windows capped at 24 months (`min(months_before, months_after, 24)`). Aggregate crashes across the 15 sites declined from 80 before installation to 64 after (-20.0 percent), and total injuries fell from 99 to 69 (-30.3 percent): six intersections recorded fewer crashes, five recorded no change, and four recorded increases. For the two sites with zero pre-installation crashes and post-installation crashes (`CQ21-0749` and `CQ20-1328`), `pct_change` is left blank rather than forced to an artificial percentage. Because this is a small uncontrolled before-after sample (n=15) without a matched comparison group, it is descriptive and cannot separate intervention effects from regression to the mean or broader citywide crash trends.

---

## 8. Speed bump denial reason taxonomy

Free-text `denialreason` entries in SRTS are categorized in `_categorize_srts_denial()` (`generate_charts.py`):

| Category | Matching rule |
|----------|---------------|
| `Speed < 30 mph` | Contains `speed` and (`below` or `radar`) |
| `Driveways` | Contains `driveway` or `curb cut` |
| `Street Too Short` | Contains `street too short` or `block` |
| `Stop Controls` | Contains `stop control` |
| `Bus Route` | Contains `bus` |
| `Near Speed Camera` | Contains `camera` |
| `Not Specified` | Blank or null |
| `Other` | Remaining text reasons |

---

## 9. Reproducibility and visual standards

Charts follow `~/sites/electoralanalytics-site/docs/style/dataviz.md` using the Option A Civic Broadsheet palette (navy `#1D4B73` for Queens CB 5, gold `#B5882B` for citywide comparison, crimson `#A63A32` for explicit denials, green `#3E7B57` for approvals, and warm taupe `#8A7E66` for neutral Signals Engineering closures).

```bash
python generate_charts.py
python generate_maps.py
python -m unittest discover -s tests
```

Running `generate_maps.py` refreshes `output/data_cb5_signal_studies_provenance.csv`, `output/source_manifest.json`, `output/curated_charts.json`, `output/data_bundle_v1.0.zip`, and root `data_bundle_v1.0.zip`.

---

## 10. Data integrity audit log

### February 13, 2026 audit
Resolved six pipeline defects: excluded coordinate-less crash rows from `_filter_points_in_cb5()`, routed Chart 01d and Chart 15 through the shared polygon-filtered SRTS loader `_load_cb5_srts_full()`, enforced the 2020 through 2025 year filter on Chart 06, normalized reversed street pairs with `_normalize_intersection()`, added 150-meter greedy spatial deduplication (`_spatial_dedup()`), and sorted Chart 09c independently by injury count.

### November 26, 2026 accuracy and taxonomy revision
Resolved five additional data and methodological defects:
1. **Separated neutral Signals Engineering closures from explicit denials:** Stopped counting `Engineering Study Completed (Signals Engineering)` as `Denied`, exposing three transparent public signal-study statuses and eliminating both the fabricated 100 percent LPI/Left Turn denial bars and the spurious crash-proximity disparity (explicit denials compared with approvals yield `p=0.913954`, while neutral arterial closures show median 28.0 crashes).
2. **Completed full 2020 through 2025 Queens CB 5 coverage:** Extracted 22 polygon-verified fourth-quarter 2025 Queens CB 5 signal studies (October 14 through December 29, 2025) from `data_raw/signal_studies_citywide.csv` so the curated file spans the complete six-year window.
3. **Deduplicated `CQ21-0749` (`id=165435`):** Removed two identical duplicate rows from `output/data_cb5_signal_studies.csv`, reducing unique approved non-APS signal studies from 42 to 40.
4. **Captured DOT approval typo (`Conditional Signal Appoval`):** Added `'appoval'` matching in `classify_outcome()` so 70 citywide conditional approvals are counted as explicit approvals rather than pending.
5. **Guarded zero-baseline percentage changes:** Left `pct_change` blank (CSV) and `null` (JSON) for zero-before-crash sites (`CQ21-0749` and `CQ20-1328`) in `table_before_after_installed.csv` and updated the interactive map inspector accordingly.

---

## 11. Summary of key findings

1. **Queens CB 5 faces an 85.3 percent explicit signal-study denial rate (233 of 273 explicit decisions in 2020 through 2025), exceeding the 77.8 percent citywide explicit rate.** Another 179 closed non-APS studies carried the neutral `Engineering Study Completed (Signals Engineering)` label without public approval or denial status.
2. **Speed-bump denials reached 98.6 percent across 2020 through 2025 (430 of 436 resolved requests) and 100.0 percent in 2024 and 2025.** Measured 85th-percentile radar speed below 30 mph accounted for 84.7 percent of denials (364 of 430).
3. **Explicitly denied and explicitly approved signal-study intersections show identical median crash proximity (10.0 crashes within 150 meters; Mann-Whitney p=0.913954).** By contrast, the 173 intersections closed under `Engineering Study Completed (Signals Engineering)` sit on busier signalized arterials with a median of 28.0 nearby crashes (p < 0.0001).
4. **Even among explicit denials alone, major crash hotspots remain unaddressed:** the top explicitly denied intersection (`Hamilton Pl & Perry Ave`, `CQ22-1495`) recorded 65 injury or fatal crashes within 150 meters, and four of the top 15 explicitly denied intersections experienced a fatality during 2020 through 2025.
5. **Approval does not guarantee installation.** Twenty-five of 40 approved non-APS signal studies (62.5 percent) lack a recorded installation date, and across the full 1999 through 2025 SRTS record, more speed-bump approvals were cancelled or rejected after approval (134, or 52.5 percent) than confirmed installed (110, or 43.1 percent).
6. **Across the 15 confirmed signal-study installations with symmetric before-after windows (`table_before_after_installed.csv`), nearby crashes declined from 80 to 64 (-20.0 percent) and injuries declined from 99 to 69 (-30.3 percent).** Because this uncontrolled series lacks a comparison group, it serves as descriptive context rather than a causal estimate.
