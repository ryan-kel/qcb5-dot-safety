import csv
import json
import math
import re
import unittest
from collections import Counter
from pathlib import Path


SHARED_DATAVIZ_GUIDE = (
    Path.home() / 'sites' / 'electoralanalytics-site' / 'docs' / 'style' / 'dataviz.md'
)


class DocumentationAlignmentTest(unittest.TestCase):
    def read(self, path):
        return Path(path).read_text(encoding='utf-8')

    def csv_rows(self, path):
        with Path(path).open(newline='', encoding='utf-8') as handle:
            return list(csv.DictReader(handle))

    def classify_signal_status(self, status):
        status = (status or '').lower()
        if 'denial' in status:
            return 'denied'
        approved_terms = ['approval', 'appoval', 'approved', 'aps installed', 'aps ranking', 'aps design']
        if any(term in status for term in approved_terms):
            return 'approved'
        if 'engineering study completed' in status:
            return 'completed_no_decision'
        return 'pending'

    def test_curated_signal_studies_deduplicated_and_full_2025_coverage(self):
        rows = self.csv_rows('output/data_cb5_signal_studies.csv')
        self.assertEqual(len(rows), 519)
        keys = [(r['id'], r['referencenumber']) for r in rows]
        self.assertEqual(len(keys), len(set(keys)), 'Duplicate (id, referencenumber) rows in curated CSV')
        dates = sorted(r['daterequested'][:10] for r in rows if r.get('daterequested'))
        self.assertEqual(dates[0], '2020-01-07')
        self.assertGreaterEqual(dates[-1], '2025-12-20')

        prov = self.csv_rows('output/data_cb5_signal_studies_provenance.csv')
        self.assertEqual(len(prov), 519)
        statuses = Counter(r['raw_match_status'] for r in prov)
        self.assertEqual(statuses['missing_from_raw_snapshot'], 0)
        self.assertEqual(statuses['matched'], 518)
        self.assertEqual(statuses['duplicate_raw_match'], 1)

    def test_readme_documents_canonical_run_path_and_curated_input(self):
        text = self.read('README.md')
        self.assertIn('Reproduce current committed outputs', text)
        self.assertIn('Live data refresh', text)
        self.assertIn('python scripts_fetch_data.py', text)
        self.assertIn('python generate_charts.py', text)
        self.assertIn('python generate_maps.py', text)
        self.assertIn('python scripts_validate_outputs.py', text)
        self.assertIn('uses the committed `data_raw/` snapshot', text)
        self.assertIn('output/data_cb5_signal_studies.csv` is a curated input', text)
        self.assertIn('data_cb5_signal_studies_provenance.csv', text)
        self.assertIn('518 single matched rows', text)
        self.assertIn('data_unmatched_signal_geocodes.csv', text)
        self.assertIn('output/source_manifest.json', text)
        self.assertIn('data_raw/fetch_manifest.json', text)
        self.assertNotIn('analysis_notebook.ipynb', text)
        self.assertNotIn('court-mandated', text)
        self.assertNotIn('federal lawsuit', text)
        self.assertIn('date.today().year - 1', self.read('generate_maps.py'))

    def test_style_guide_matches_last_complete_year_window(self):
        if not SHARED_DATAVIZ_GUIDE.exists():
            self.skipTest('Shared dataviz guide not present at ~/sites path')
        text = SHARED_DATAVIZ_GUIDE.read_text(encoding='utf-8')
        self.assertIn('last complete calendar year', text)
        self.assertIn('date.today().year - 1', text)

    def test_public_copy_uses_style_guide_comparison_language(self):
        public_docs = [
            'output/METHODOLOGY.md',
            'REFERENCE_data_dictionary.md',
        ]
        for path in public_docs:
            text = self.read(path)
            self.assertNotRegex(text, r'\b[vV]s\.?\b|versus', path)

        chart_code = self.read('generate_charts.py')
        map_code = self.read('generate_maps.py')
        self.assertIn('Queens CB 5 and citywide explicit signal study denial rates by year', chart_code)
        self.assertIn('Queens CB 5 and citywide speed bump denial rates by year', chart_code)
        self.assertIn('DOT explicit denial rates by request type: Queens CB 5 and citywide', chart_code)
        self.assertIn('Crash proximity by outcome:', map_code)
        for stale_phrase in [
            'QCB5 Signal Study Denial Rates by Year, vs. Citywide',
            'QCB5 Speed Bump Denial Rates by Year, vs. Citywide',
            'QCB5 vs. Citywide',
            'Signal Studies & Speed Bumps vs.',
            'Requests vs.',
            'Denied vs. Approved',
        ]:
            self.assertNotIn(stale_phrase, chart_code)
            self.assertNotIn(stale_phrase, map_code)

    def test_source_docs_match_current_fetch_logic(self):
        text = self.read('REFERENCE_data_sources.md')
        self.assertIn('311 Service Requests from 2020 to Present', text)
        self.assertNotIn('311-Service-Requests-from-2010-to-Present', text)
        self.assertIn('Speed-Reducer-Tracking-System-SRTS-/9n6h-pt9g', text)
        self.assertNotIn('Speed-Reducer-Tracking-System/9n6h-pt9g', text)
        self.assertIn('bounding-box candidates', text)
        self.assertIn('does not require `borough=', text)
        self.assertNotIn("Filtered for `borough`='QUEENS'", text)

    def test_boundary_docs_use_current_srts_polygon_counts(self):
        text = self.read('REFERENCE_cb5_boundaries.md')
        self.assertIn('| 1 | Resolved raw records (`cb=405`) | 2,170 |', text)
        self.assertIn('| 2 | After polygon boundary filter | 2,142 |', text)
        self.assertIn('| Excluded | Excluded by polygon filter | 28 |', text)
        self.assertIn('| Feature id | `405` |', text)
        self.assertIn('| Coordinate points | `51` |', text)
        self.assertIn('| Bounds | lon -73.924519 to -73.855294; lat 40.682342 to 40.735120 |', text)
        self.assertNotIn('Wikipedia', text)

    def test_methodology_uses_exact_srts_boundary_counts_and_existing_references(self):
        text = self.read('output/METHODOLOGY.md')
        self.assertIn('28 resolved records excluded', text)
        self.assertIn('2,170 resolved `cb=405` SRTS records narrow to 2,142 retained', text)
        self.assertNotIn('~26', text)
        self.assertNotIn('decisions.md', text)

    def test_data_dictionary_signal_request_type_counts_match_raw_snapshot(self):
        text = self.read('REFERENCE_data_dictionary.md')
        rows = self.csv_rows('data_raw/signal_studies_citywide.csv')
        request_types = [
            'Traffic Signal',
            'All-Way Stop',
            'Accessible Pedestrian Signal',
            'Left Turn Arrow/Signal',
            'Leading Pedestrian Interval',
        ]
        for request_type in request_types:
            matching = [row for row in rows if row['requesttype'] == request_type]
            resolved = [
                row for row in matching
                if self.classify_signal_status(row['statusdescription']) in {'denied', 'approved'}
            ]
            denied = [
                row for row in resolved
                if self.classify_signal_status(row['statusdescription']) == 'denied'
            ]
            completed = [
                row for row in matching
                if self.classify_signal_status(row['statusdescription']) == 'completed_no_decision'
            ]
            denial_rate = round(len(denied) / len(resolved) * 100, 1)
            self.assertIn(f'| {request_type} |', text)
            self.assertIn(f'| {len(matching):,} | {denial_rate:.1f}%', text)
            self.assertIn(f'| {len(completed):,} |', text)

    def test_data_dictionary_aps_counts_match_raw_snapshot(self):
        text = self.read('REFERENCE_data_dictionary.md')
        rows = self.csv_rows('data_raw/aps_installed_citywide.csv')
        borough_counts = Counter(row['borough'] for row in rows)
        cb5_count = sum(1 for row in rows if row['borocd'].strip() == '405')

        self.assertIn(f'**Records in current committed raw snapshot**: {len(rows):,} installed citywide', text)
        for borough in ['Brooklyn', 'Queens', 'Bronx', 'Manhattan', 'Staten Island']:
            self.assertIn(f'| {borough} | {borough_counts[borough]:,} |', text)
        self.assertIn(f'| **Queens CB 5 (`borocd=405`)** | **{cb5_count:,}** |', text)

    def test_data_dictionary_srts_denial_reasons_match_generated_table(self):
        text = self.read('REFERENCE_data_dictionary.md')
        for row in self.csv_rows('output/table_05b_cb5_denial_reasons.csv'):
            self.assertIn(f"| {row['Reason']} | {int(row['Count']):,} |", text)
        self.assertNotIn('34,245', text)

    def test_methodology_has_updated_key_counts_and_no_draft_blockers(self):
        text = self.read('output/METHODOLOGY.md')
        self.assertIn('Data and scope note', text)
        self.assertNotIn('publication still requires human review', text)
        self.assertIn('| Signal Studies | `(w76s-c5u4)` | `data_raw/signal_studies_citywide.csv` | 76,748 |', text)
        self.assertIn('| Queens CB 5 Signal Studies | Curated | `output/data_cb5_signal_studies.csv` | 519 |', text)
        self.assertIn('97.8% geocoded (442/452)', text)
        self.assertIn('data_unmatched_signal_geocodes.csv', text)
        self.assertIn('518 rows match a unique raw record', text)
        self.assertIn('measured 85th-percentile radar travel speed', text)
        self.assertNotIn('Batting Average Analysis', text)
        self.assertNotIn('Data fetched: 2026-02-11', text)
        self.assertNotIn('hard-capped at 2025', text)
        self.assertNotIn('p=0.000743', text)

    def test_methodology_references_current_generated_chart_artifacts(self):
        text = self.read('output/METHODOLOGY.md')
        for current_name in [
            'chart_03a_signal_volume.png',
            'chart_03b_signal_denial_rates.png',
            'chart_03c_srts_volume.png',
            'chart_03d_srts_denial_rates.png',
            'chart_05a_queens_cb_denial_rates.png',
            'chart_05b_denial_reasons.png',
            'chart_05c_denial_reasons_by_year.png',
            'chart_08a_crash_count.png',
            'chart_08b_crash_injuries.png',
        ]:
            self.assertIn(current_name, text)
        for stale_name in [
            'chart_03_year_over_year_print.png',
            'chart_03_year_over_year_print_hires.png',
            'chart_03_year_over_year_trends.png',
            'chart_05_speed_bump_analysis.png',
            'chart_05_speed_bump_analysis_print.png',
            'chart_08_crash_hotspots_cb5.png',
        ]:
            self.assertNotIn(stale_name, text)

    def test_public_docs_reference_existing_or_explicitly_optional_files(self):
        docs = [
            'README.md',
            'REFERENCE_data_dictionary.md',
            'REFERENCE_data_sources.md',
            'REFERENCE_cb5_boundaries.md',
            'output/METHODOLOGY.md',
        ]
        allowed_optional = {
            'data_raw/fetch_manifest.json',
            'data_raw/311_cb5_dot_2020plus.csv',
            '~/sites/electoralanalytics-site/docs/style/dataviz.md',
        }
        reference_pattern = re.compile(
            r'`([^`\s]+\.(?:csv|png|html|json|md|zip|geojson))`'
            r'|\(([^)\s]+\.(?:csv|png|html|json|md|zip|geojson))\)'
        )

        missing = []
        for doc in docs:
            base = Path(doc).parent
            text = self.read(doc)
            refs = sorted({match[0] or match[1] for match in reference_pattern.findall(text)})
            for ref in refs:
                if ref.startswith(('http://', 'https://')) or ref in allowed_optional:
                    continue
                candidates = [Path(ref)]
                if doc.startswith('output/') and not ref.startswith(('output/', 'data_raw/')):
                    candidates.append(base / ref)
                if not any(candidate.exists() for candidate in candidates):
                    missing.append((doc, ref))

        self.assertEqual(missing, [])

    def test_data_dictionary_does_not_claim_raw_signal_reference_numbers_are_unique(self):
        text = self.read('REFERENCE_data_dictionary.md')
        self.assertIn('not guaranteed unique in the committed raw snapshot', text)
        self.assertIn('output/table_01d_denied_vs_approved.csv', text)
        self.assertNotIn('| `referencenumber` | Unique request ID |', text)

    def test_methodology_uses_statistically_precise_language(self):
        text = self.read('output/METHODOLOGY.md')
        aggregate = self.csv_rows('output/table_09b_aggregate_comparison.csv')
        signal_denied = next(row for row in aggregate if row['Dataset'] == 'Signal Studies' and row['Outcome'] == 'denied')
        signal_completed = next(row for row in aggregate if row['Dataset'] == 'Signal Studies' and row['Outcome'] == 'completed_no_decision')
        srts = next(row for row in aggregate if row['Dataset'] == 'SRTS' and row['Outcome'] == 'denied')

        self.assertIn('Within the geocoded signal-study subset', text)
        self.assertIn(f"Mann-Whitney p={signal_denied['Mann-Whitney p-value (crashes)']}", text)
        self.assertIn(f"p={srts['Mann-Whitney p-value (crashes)']}", text)
        self.assertEqual(float(signal_completed['Median Crashes 150m']), 28.0)
        self.assertIn('tied-rank variance correction', text)
        self.assertIn('proves causation or shows DOT intent', text)
        self.assertIn('p-values are not the probability', text)
        self.assertNotIn('systematically denying requests at more dangerous locations', text)

    def test_before_after_zero_baseline_pct_change_guarded(self):
        rows = self.csv_rows('output/table_before_after_installed.csv')
        self.assertEqual(len(rows), 15)
        for row in rows:
            bc = int(row['before_crashes'])
            ac = int(row['after_crashes'])
            if bc == 0 and ac > 0:
                self.assertEqual(row['pct_change'], '', f"Expected blank pct_change for zero-baseline {row['referencenumber']}")

        map_data = json.loads(self.read('output/map_data.json'))
        for ba in map_data['effectiveness']:
            if ba['bc'] == 0 and ba['ac'] > 0:
                self.assertIsNone(ba['pct'], f"Expected null pct for zero-baseline {ba['ref']}")

    def test_public_language_avoids_unsupported_legal_and_causal_claims(self):
        public_paths = [
            'output/METHODOLOGY.md',
            'REFERENCE_data_dictionary.md',
            'generate_charts.py',
            'generate_maps.py',
            'templates/map_02_template.html',
            'output/map_02_interactive_explorer.html',
        ]
        unsupported_phrases = [
            'court-mandated',
            'Court-mandated',
            'federal lawsuit',
            'American Council of the Blind',
            'mandating installation',
            'unfulfillable',
            'system cannot grant',
            'institutional refusal',
            'DOT said no',
            'near-universal denial',
            'masking the reality',
            'requires no statistical interpretation',
            'ceased to function as a public service',
            'most alarming trend',
            'suggests the infrastructure works',
            'driven almost entirely',
            'unreasonable request patterns',
        ]
        for path in public_paths:
            text = self.read(path)
            for phrase in unsupported_phrases:
                self.assertNotIn(phrase, text, f'{phrase!r} in {path}')

        self.assertIn('Installed APS inventory.', self.read('templates/map_02_template.html'))
        self.assertIn('Installed APS inventory.', self.read('output/map_02_interactive_explorer.html'))
        self.assertIn('APS inventory (excl. from denial rates)', self.read('generate_charts.py'))

    def test_methodology_headline_counts_match_current_tables(self):
        text = self.read('output/METHODOLOGY.md')
        rows = self.csv_rows('output/table_01d_denied_vs_approved.csv')
        signal = next(row for row in rows if row['Dataset'] == 'Signal Studies (Excl. APS)')
        speed_bumps = next(row for row in rows if row['Dataset'] == 'Speed Bumps')

        self.assertEqual(int(signal['Denied']), 233)
        self.assertEqual(int(signal['Approved']), 40)
        self.assertEqual(int(signal['Completed (No Public Decision)']), 179)
        self.assertIn(
            f"{signal['Denied']} explicitly denied, {signal['Approved']} explicitly approved, and {signal['Completed (No Public Decision)']} completed without a public decision label",
            text,
        )
        self.assertIn(f"{speed_bumps['Denied']} denied (`Not Feasible`, {speed_bumps['Denial Rate (%)']} percent)", text)
        self.assertIn(f"n={speed_bumps['Denied']} denials", text)

    def test_table_04_does_not_fabricate_lpi_or_left_turn_denials(self):
        rows = {r['Request Type']: r for r in self.csv_rows('output/table_04_denial_rates_by_type.csv')}
        for rtype in ('Left Turn Arrow/Signal', 'Leading Pedestrian Interval'):
            self.assertEqual(int(rows[rtype]['CB5 Explicit Decisions']), 0)
            self.assertEqual(rows[rtype]['CB5 Denial Rate (%)'], '')
            self.assertGreater(int(rows[rtype]['CB5 Completed (No Public Decision)']), 0)

    def test_methodology_map_layer_counts_match_current_exports(self):
        text = self.read('output/METHODOLOGY.md')
        layers = [
            ('Injury Crashes', 'ON', 'map_layer_crashes.csv'),
            ('Denied Signal Studies', 'ON', 'map_layer_denied_signals.csv'),
            ('Approved Signal Studies', 'ON', 'map_layer_approved_signals.csv'),
            ('Completed Signal Studies (No Public Label)', 'ON', 'map_layer_completed_signals.csv'),
            ('Denied Speed Bumps', 'ON', 'map_layer_denied_speed_bumps.csv'),
            ('Approved Speed Bumps', 'ON', 'map_layer_approved_speed_bumps.csv'),
            ('APS Installed', 'OFF', 'map_layer_aps_installed.csv'),
        ]
        for label, default, csv_name in layers:
            rows = len(self.csv_rows(f'output/{csv_name}'))
            self.assertIn(f'| {label} | {default} | {rows:,} | `{csv_name}` |', text)

    def test_methodology_srts_funnel_matches_current_table(self):
        text = self.read('output/METHODOLOGY.md')
        rows = {row['Category']: row for row in self.csv_rows('output/table_15_srts_funnel.csv')}
        total = rows['Total Approved (Feasible)']
        installed = rows['Confirmed Installed']
        cancelled = rows['Cancelled / Rejected']
        closed = rows['Closed (No Install)']
        waiting = rows['Still Waiting']

        self.assertIn(f"{total['Count']} Queens CB 5 speed-bump approvals", text)
        self.assertIn(f"Confirmed Installed stands at {installed['Count']} ({installed['Percent']} percent)", text)
        self.assertIn(f"Cancelled/Rejected stands at {cancelled['Count']} ({cancelled['Percent']} percent)", text)
        self.assertIn(f"Closed Without Install stands at {closed['Count']} ({closed['Percent']} percent)", text)
        self.assertIn(f"Still Waiting stands at {waiting['Count']} ({waiting['Percent']} percent)", text)

    def test_srts_pipeline_docs_do_not_reintroduce_cross_street_exclusion(self):
        self.assertNotIn(
            'cb=405 + cross-street exclusion + polygon filter',
            self.read('generate_maps.py'),
        )

    def test_export_map_dependency_is_declared(self):
        export_script = self.read('export_map_png.py')
        requirements = self.read('requirements.txt')
        readme = self.read('README.md')
        self.assertIn('from playwright.sync_api import sync_playwright', export_script)
        self.assertIn('playwright>=', requirements)
        self.assertIn('python -m pip install -r requirements.txt', readme)
        self.assertIn('python -m playwright install chromium', readme)
        self.assertNotIn('npm install', readme)
        self.assertFalse(Path('package.json').exists())
        self.assertFalse(Path('package-lock.json').exists())

    def test_fetch_script_does_not_reference_known_stale_boundary_endpoints(self):
        text = self.read('scripts_fetch_data.py')
        self.assertNotIn('jp9i-3b7y', text)
        self.assertNotIn('yfnk-k7r4', text)
        self.assertNotIn('5crt-au7u', text)
        self.assertNotIn('311-Service-Requests-from-2010-to-Present', text)
        self.assertIn('311-Service-Requests-from-2020-to-Present', text)

    def test_interactive_explorer_security_theme_and_external_data(self):
        self.assertFalse(Path('output/map_01_crash_denial_overlay.html').exists())
        map_path = Path('output/map_02_interactive_explorer.html')
        self.assertTrue(map_path.exists())
        self.assertLess(map_path.stat().st_size, 100_000)
        html = map_path.read_text(encoding='utf-8')
        self.assertIn("fetch(cacheBust('map_data.json'))", html)
        self.assertNotIn('var DATA = {', html)
        self.assertIn('var yearStart = 2020, yearEnd = 2025;', html)
        self.assertIn('data-layer="completedSignals"', html)
        self.assertNotIn('body.embedded #year-filter-section', html)
        self.assertNotIn("'*'", html)
        self.assertIn("ev.origin !== window.location.origin", html)
        self.assertIn("sha384-sHL9NAb7lN7rfvG5lfHpm643Xkcjzp4jFvuavGOndn6pjVqS6ny56CAt3nsEVT4H", html)
        self.assertIn("sha384-cxOPjt7s7Iz04uaHJceBmS+qpjv2JkIHNVcuOrM+YHwZOmJGBXI00mdUXEq65HTH", html)
        self.assertIn("sha384-pmjIAcz2bAn0xukfxADbZIb3t8oRT9Sv0rvO+BR5Csr6Dhqq+nZs59P0pPKQJkEV", html)
        self.assertIn("sha384-wgw+aLYNQ7dlhK47ZPK7FRACiq7ROZwgFNg0m04avm4CaXS+Z9Y7nMu8yNjBKYC+", html)
        self.assertIn("sha384-eXVCORTRlv4FUUgS/xmOyr66XBVraen8ATNLMESp92FKXLAMiKkerixTiBvXriZr", html)
        self.assertIn("ea-color-scheme", html)
        self.assertIn("ea-standalone-bar", html)
        self.assertIn("IBM+Plex+Sans", html)
        self.assertIn("dark_all", html)
        self.assertIn("key=cb1_2949_1_9bd5bcde55f90cb1ce920410", html)
        self.assertIn('role="combobox"', html)
        self.assertIn("zoomSnap: 0.25", html)
        self.assertIn("scrollWheelZoom: !isEmbedded", html)
        self.assertIn("prefers-reduced-motion: reduce", html)
        self.assertIn("#7C5B12", html)
        self.assertIn("#C43E2F", html)
        self.assertIn("#1D6F8A", html)
        self.assertIn("makeDiamondIcon", html)
        self.assertNotIn("outline: none", html)
        self.assertLess(html.index('id="panel"'), html.index('id="map"'))
        curated = json.loads(Path('output/curated_charts.json').read_text(encoding='utf-8'))
        self.assertEqual(6, len(curated['summary_charts']))
        for item in curated['summary_charts']:
            self.assertTrue((Path('output') / item['file']).exists(), item['file'])
            self.assertNotIn('QCB5', item['title'])

    def test_map_data_street_normalization_and_spatial_veracity(self):
        from shapely.geometry import Point, shape
        from shapely.ops import transform

        data = json.loads(Path('output/map_data.json').read_text(encoding='utf-8'))
        boundary_gj = json.loads(Path('data_raw/cb5_boundary.geojson').read_text(encoding='utf-8'))
        cb5_geom = shape(boundary_gj['features'][0]['geometry'])
        cos_lat = math.cos(math.radians(40.71))
        cb5_m = transform(lambda x, y, z=None: (x * 111320 * cos_lat, y * 111320), cb5_geom)

        def is_all_caps(val):
            letters = [c for c in val if c.isalpha()]
            return len(letters) >= 4 and all(c.isupper() for c in letters)

        # 1. Zero ALL-CAPS or redundant whitespace in displayed street/label fields
        for key in (
            'crashes', 'deniedSignals', 'approvedSignals', 'completedSignals',
            'deniedSrts', 'approvedSrts', 'aps', 'effectiveness', 'top15', 'top10crashes',
        ):
            self.assertGreater(len(data[key]), 0, f'Empty map layer: {key}')
            for rec in data[key]:
                lat, lon = rec.get('lat'), rec.get('lon')
                self.assertIsNotNone(lat, f'{key} missing lat')
                self.assertIsNotNone(lon, f'{key} missing lon')
                self.assertTrue(40.65 <= lat <= 40.76 and -73.95 <= lon <= -73.84, (key, lat, lon))
                pt_m = Point(lon * 111320 * cos_lat, lat * 111320)
                dist_m = 0.0 if cb5_m.contains(pt_m) else cb5_m.distance(pt_m)
                self.assertLessEqual(dist_m, 150.0, f'{key} point >150m outside CB5: {rec}')
                for fld in ('on', 'off', 'main', 'cross', 'from', 'to', 'loc', 'name', 'school', 'status'):
                    val = rec.get(fld)
                    if isinstance(val, str) and val:
                        self.assertFalse(is_all_caps(val), f'ALL-CAPS in {key}.{fld}: {val!r}')
                        self.assertEqual(val, val.strip(), f'Edge whitespace in {key}.{fld}: {val!r}')
                        self.assertNotIn('  ', val, f'Double space in {key}.{fld}: {val!r}')

        for ref, entry in data['searchIndex'].items():
            lbl = entry.get('label', '')
            self.assertFalse(is_all_caps(lbl), f'ALL-CAPS searchIndex[{ref}]: {lbl!r}')
            self.assertEqual(lbl, lbl.strip())
            self.assertNotIn('  ', lbl)

        # 2. Canonical intersection deduplication and genuine explicit denials in Top 15
        top10 = {r['name']: r['cr'] for r in data['top10crashes']}
        self.assertGreaterEqual(top10.get('Borden Ave & Maurice Ave', 0), 58)
        self.assertGreaterEqual(top10.get('Cypress Ave & Vermont Pl', 0), 48)
        self.assertEqual(data['top15'][0]['name'], 'Hamilton Pl & Perry Ave')
        self.assertEqual(data['top15'][0]['cr'], 65)


if __name__ == '__main__':
    unittest.main()
