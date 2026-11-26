"""
Chart Generation for CB5 Safety Infrastructure Analysis
========================================================
Generates all charts and saves to output/ directory.

Usage:
    python generate_charts.py
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
from shapely.geometry import shape, Point
from shapely.prepared import prep
import json
import warnings
import os
import datetime
from street_norm import format_nyc_intersection, format_nyc_street

warnings.filterwarnings('ignore')

# === CONFIGURATION ===
DATA_DIR = "data_raw"
OUTPUT_DIR = "output"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Study window: 2020 through the last COMPLETE calendar year.
# The partial current year is excluded (auto-extends every Jan 1).
STUDY_START_YEAR = 2020
LAST_COMPLETE_YEAR = datetime.date.today().year - 1   # complete calendar years only; partial current year excluded

CB5_BOUNDARY_PATH = f"{DATA_DIR}/cb5_boundary.geojson"
CB5_BOUNDARY_URL = "https://raw.githubusercontent.com/nycehs/NYC_geography/master/CD.geo.json"

# Editorial styling — Option A Civic Broadsheet sans-serif
plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.sans-serif': ['IBM Plex Sans', 'DejaVu Sans', 'Helvetica', 'Arial'],
    'font.size': 10.5,
    'text.color': '#132230',
    'axes.labelcolor': '#4D5E6D',
    'axes.edgecolor': '#BAC6D3',
    'axes.linewidth': 0.8,
    'axes.titlesize': 12.5,
    'axes.titleweight': 'bold',
    'axes.labelsize': 10.5,
    'axes.labelweight': 'bold',
    'axes.spines.top': False,
    'axes.spines.right': False,
    'xtick.labelsize': 9.5,
    'ytick.labelsize': 9.5,
    'xtick.color': '#4D5E6D',
    'ytick.color': '#4D5E6D',
    'legend.fontsize': 9.5,
    'legend.frameon': True,
    'legend.facecolor': '#FFFFFF',
    'legend.edgecolor': '#DCE2E8',
    'figure.dpi': 150,
    'savefig.dpi': 300,
    'axes.grid': True,
    'grid.color': '#DCE2E8',
    'grid.alpha': 0.7,
    'grid.linestyle': '--',
})

# Color scheme — Option A Civic Broadsheet unified palette
COLORS = {
    'primary': '#1D4B73',      # Civic navy — CB5 / main data
    'secondary': '#64748B',    # Slate — citywide lines in trend charts
    'citywide': '#B5882B',     # Editorial gold — citywide comparison bars/lines
    'cb5_highlight': '#132230', # Deep ink — CB5 bar in ranked comparisons
    'denied': '#A63A32',       # Muted crimson — denial-themed bars (unified w/ maps)
    'approved': '#3E7B57',     # Civic green — approval-themed bars (unified w/ maps)
    'neutral': '#8A7E66',      # Warm slate-taupe — completed without public decision label
    'avg_line': '#B5882B',     # Editorial gold dashed — citywide average reference lines
    'crash': '#4E6B84',        # Slate-navy — crash data (unified w/ maps)
    'crash_alt': '#94ADC4',    # Light slate-blue — injury data (unified w/ maps)
    'aps': '#6B5B95',          # Muted violet — APS-specific charts
}

# Denial-reason gradient (darkest to lightest, for ranked horizontal bars)
DENIAL_SHADES = ['#7F2822', '#A63A32', '#BD5850', '#CF7A73', '#DDA09A', '#E8C0BC', '#F2DCDA']

# Categorical palette (for multi-line series, stacked bars, etc.)
CATEGORY_PALETTE = ['#1D4B73', '#B5882B', '#A63A32', '#3E7B57', '#6B5B95', '#4E6B84', '#64748B']


def _load_cb5_boundary():
    """Load CB5 boundary GeoJSON, downloading if needed."""
    if os.path.exists(CB5_BOUNDARY_PATH):
        with open(CB5_BOUNDARY_PATH) as f:
            return json.load(f)

    print("  Downloading CB5 boundary GeoJSON...")
    import requests
    resp = requests.get(CB5_BOUNDARY_URL, timeout=30)
    resp.raise_for_status()
    all_districts = resp.json()

    for feature in all_districts.get('features', []):
        if feature.get('properties', {}).get('GEOCODE') == 405:
            cb5_geojson = {"type": "FeatureCollection", "features": [feature]}
            with open(CB5_BOUNDARY_PATH, 'w') as f:
                json.dump(cb5_geojson, f)
            return cb5_geojson

    raise ValueError("Could not find GEOCODE=405 in community districts GeoJSON")


def _load_cb5_polygon():
    """Load the CB5 boundary as a shapely polygon."""
    geojson = _load_cb5_boundary()
    return shape(geojson['features'][0]['geometry'])


def _filter_points_in_cb5(df, lat_col='latitude', lon_col='longitude'):
    """Filter a DataFrame to only rows whose coordinates fall inside the CB5 polygon.

    Returns (filtered_df, n_excluded).
    """
    poly = _load_cb5_polygon()
    prepared = prep(poly)

    has_coords = df[lat_col].notna() & df[lon_col].notna()
    with_coords = df[has_coords]
    n_no_coords = (~has_coords).sum()

    inside = with_coords.apply(
        lambda r: prepared.contains(Point(r[lon_col], r[lat_col])), axis=1
    )
    filtered = with_coords[inside]
    n_excluded = (~inside).sum() + n_no_coords
    if n_no_coords > 0:
        print(f"    ({n_no_coords:,} rows without coordinates excluded)")
    return filtered, n_excluded


def load_data():
    """Load all datasets."""
    print("Loading datasets...")

    signal_studies = pd.read_csv(f'{DATA_DIR}/signal_studies_citywide.csv', low_memory=False)
    srts = pd.read_csv(f'{DATA_DIR}/srts_citywide.csv', low_memory=False)
    crashes = pd.read_csv(f'{DATA_DIR}/crashes_queens_2020plus.csv', low_memory=False)
    # Pre-filtered CB5 signal studies: Queens borough records filtered to CB5 boundary streets.
    # This file is a curated input — not auto-generated by this pipeline — because signal studies
    # lack a community board field. CB5 membership is determined by street-name matching against
    # known CB5 boundary streets (see REFERENCE_cb5_boundaries.md).
    cb5_studies = pd.read_csv(f'{OUTPUT_DIR}/data_cb5_signal_studies.csv', low_memory=False)

    print(f"  Signal Studies: {len(signal_studies):,}")
    print(f"  Speed Bumps (SRTS): {len(srts):,}")
    print(f"  Crashes: {len(crashes):,}")
    print(f"  CB5 Studies: {len(cb5_studies):,}")

    return signal_studies, srts, crashes, cb5_studies


def prepare_data(signal_studies, srts, crashes, cb5_studies):
    """Prepare and filter datasets."""

    def classify_outcome(status):
        if pd.isna(status):
            return 'unknown'
        s = str(status).lower()
        if 'denial' in s:
            return 'denied'
        if any(term in s for term in (
            'approval', 'appoval', 'approved',
            'aps installed', 'aps ranking', 'aps design',
        )):
            return 'approved'
        if 'engineering study completed' in s:
            return 'completed_no_decision'
        return 'pending'

    # Process signal studies
    signal_studies['outcome'] = signal_studies['statusdescription'].apply(classify_outcome)
    signal_studies['daterequested'] = pd.to_datetime(signal_studies['daterequested'], errors='coerce')
    signal_studies['year'] = signal_studies['daterequested'].dt.year

    cb5_studies['outcome'] = cb5_studies['statusdescription'].apply(classify_outcome)
    cb5_studies['daterequested'] = pd.to_datetime(cb5_studies['daterequested'], errors='coerce')
    cb5_studies['year'] = cb5_studies['daterequested'].dt.year

    # Process SRTS
    srts['cb_num'] = pd.to_numeric(srts['cb'], errors='coerce')
    srts['requestdate'] = pd.to_datetime(srts['requestdate'], errors='coerce')
    srts['year'] = srts['requestdate'].dt.year

    # All non-APS records (for volume counts)
    signal_no_aps = signal_studies[signal_studies['requesttype'] != 'Accessible Pedestrian Signal']
    cb5_no_aps = cb5_studies[cb5_studies['requesttype'] != 'Accessible Pedestrian Signal']

    # Explicit public decisions only (denied or approved) — denominator for explicit denial/approval rates
    signal_resolved = signal_studies[signal_studies['outcome'].isin(['denied', 'approved'])]
    signal_resolved_no_aps = signal_resolved[signal_resolved['requesttype'] != 'Accessible Pedestrian Signal']

    cb5_resolved = cb5_studies[cb5_studies['outcome'].isin(['denied', 'approved'])]
    cb5_resolved_no_aps = cb5_resolved[cb5_resolved['requesttype'] != 'Accessible Pedestrian Signal']

    # All closed non-APS studies (includes neutral Engineering Study Completed closures)
    signal_closed_no_aps = signal_no_aps[signal_no_aps['outcome'].isin(['denied', 'approved', 'completed_no_decision'])]
    cb5_closed_no_aps = cb5_no_aps[cb5_no_aps['outcome'].isin(['denied', 'approved', 'completed_no_decision'])]

    srts_resolved = srts[srts['segmentstatusdescription'].isin(['Not Feasible', 'Feasible'])]
    cb5_srts_raw = srts_resolved[srts_resolved['cb_num'] == 405]

    # Polygon filter: the CB5 boundary polygon is the sole authority for geographic filtering.
    # All cb=405 records with coordinates are tested against the official CB5 GeoJSON polygon.
    cb5_srts = cb5_srts_raw.copy()
    cb5_srts['fromlatitude'] = pd.to_numeric(cb5_srts['fromlatitude'], errors='coerce')
    cb5_srts['fromlongitude'] = pd.to_numeric(cb5_srts['fromlongitude'], errors='coerce')
    cb5_srts, n_srts_poly = _filter_points_in_cb5(cb5_srts, lat_col='fromlatitude', lon_col='fromlongitude')
    print(f"  CB5 SRTS: {len(cb5_srts_raw):,} raw -> {len(cb5_srts):,} after polygon filter ({n_srts_poly} excluded)")

    # Process crashes
    crashes['crash_date'] = pd.to_datetime(crashes['crash_date'], errors='coerce')
    crashes['latitude'] = pd.to_numeric(crashes['latitude'], errors='coerce')
    crashes['longitude'] = pd.to_numeric(crashes['longitude'], errors='coerce')
    crashes['number_of_persons_injured'] = pd.to_numeric(crashes['number_of_persons_injured'], errors='coerce').fillna(0)
    crashes['number_of_pedestrians_injured'] = pd.to_numeric(crashes['number_of_pedestrians_injured'], errors='coerce').fillna(0)
    crashes['number_of_cyclist_injured'] = pd.to_numeric(crashes.get('number_of_cyclist_injured', 0), errors='coerce').fillna(0)
    crashes['number_of_motorist_injured'] = pd.to_numeric(crashes.get('number_of_motorist_injured', 0), errors='coerce').fillna(0)
    # Polygon filter: crashes — use actual CB5 community district boundary
    cb5_crashes, n_crash_poly = _filter_points_in_cb5(crashes)
    print(f"  CB5 Crashes: {len(cb5_crashes):,} (polygon filter, {n_crash_poly} excluded)")

    return {
        'signal_studies': signal_studies,
        'signal_no_aps': signal_no_aps,
        'signal_resolved_no_aps': signal_resolved_no_aps,
        'signal_closed_no_aps': signal_closed_no_aps,
        'cb5_studies': cb5_studies,
        'cb5_no_aps': cb5_no_aps,
        'cb5_resolved_no_aps': cb5_resolved_no_aps,
        'cb5_closed_no_aps': cb5_closed_no_aps,
        'srts': srts,
        'srts_resolved': srts_resolved,
        'cb5_srts': cb5_srts,
        'crashes': crashes,
        'cb5_crashes': cb5_crashes,
    }


# ============================================================
# Chart 01: Citywide Signal Study Requests by Borough
# ============================================================

def chart_01_request_volume_by_borough(data):
    """Chart 01: Citywide Signal Study Requests by Borough."""
    signal_studies = data['signal_studies']

    signal_capped = signal_studies[signal_studies['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)].copy()

    def normalize_borough(b):
        if pd.isna(b): return 'Unknown'
        b = str(b).strip()
        if b in ['Queens', 'Brooklyn', 'Manhattan', 'Bronx', 'Staten Island']:
            return b
        return 'Unknown'

    signal_capped['borough_clean'] = signal_capped['borough'].apply(normalize_borough)
    borough_counts = signal_capped['borough_clean'].value_counts().sort_values(ascending=True)

    fig, ax = plt.subplots(figsize=(10, 6))

    bars = ax.barh(borough_counts.index, borough_counts.values,
                   color=COLORS['primary'], edgecolor='black', zorder=3)
    for bar, val in zip(bars, borough_counts.values):
        ax.text(val + 200, bar.get_y() + bar.get_height()/2, f'{val:,}', va='center', fontsize=10)

    ax.set_xlabel('Number of Requests', fontweight='bold')
    ax.set_title(f'Citywide Signal Study Requests by Borough\n(n={len(signal_capped):,}, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR})', fontweight='bold', fontsize=12)
    ax.set_xlim(0, borough_counts.max() * 1.15)
    ax.yaxis.grid(False)

    fig.text(0.01, -0.02, 'Source: NYC Open Data — Signal Studies [w76s-c5u4]',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_01_request_volume_by_borough.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    # Save underlying data table
    borough_df = borough_counts.rename_axis('Borough').reset_index(name='Requests')
    borough_df = borough_df.sort_values('Requests', ascending=False)
    borough_df['Source Dataset'] = 'Signal Studies [w76s-c5u4]'
    borough_df.to_csv(f'{OUTPUT_DIR}/table_01a_requests_by_borough.csv', index=False)

    print("  Chart 01 saved.")


# ============================================================
# Chart 01a: QCB5 Signal Study Requests by Type
# ============================================================

def chart_01a_request_volume_by_type(data):
    """Chart 01a: QCB5 Signal Study Requests by Type."""
    cb5_studies = data['cb5_studies']

    cb5_capped = cb5_studies[cb5_studies['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)].copy()

    cb5_types = cb5_capped['requesttype'].value_counts()
    top_types = cb5_types.head(5)
    other_count = cb5_types[5:].sum()
    if other_count > 0:
        top_types = pd.concat([top_types, pd.Series({'Other': other_count})])
    top_types = top_types.sort_values(ascending=True)

    fig, ax = plt.subplots(figsize=(10, 6))

    # Hatch APS bar to flag exclusion from discretionary denial-rate calculations.
    bar_colors = [COLORS['secondary'] if label == 'Accessible Pedestrian Signal' else COLORS['primary']
                  for label in top_types.index]
    bars = ax.barh(top_types.index, top_types.values,
                   color=bar_colors, edgecolor='black', zorder=3)
    for bar, label in zip(bars, top_types.index):
        if label == 'Accessible Pedestrian Signal':
            bar.set_hatch('///')
            bar.set_edgecolor('black')

    for bar, val in zip(bars, top_types.values):
        ax.text(val + 2, bar.get_y() + bar.get_height()/2, f'{val:,}', va='center', fontsize=10)

    # APS annotation
    from matplotlib.patches import Patch
    aps_legend = Patch(facecolor=COLORS['secondary'], edgecolor='black', hatch='///',
                       label='APS inventory (excl. from denial rates)')
    ax.legend(handles=[aps_legend], loc='lower right', fontsize=8, framealpha=0.9)

    ax.set_xlabel('Number of Requests', fontweight='bold')
    cb5_min_year = int(cb5_capped['year'].min())
    cb5_max_year = min(int(cb5_capped['year'].max()), LAST_COMPLETE_YEAR)
    ax.set_title(f'QCB5 Signal Study Requests by Type\n(n={len(cb5_capped):,}, {cb5_min_year}–{cb5_max_year})', fontweight='bold', fontsize=12)
    ax.set_xlim(0, top_types.max() * 1.2)
    ax.yaxis.grid(False)

    fig.text(0.01, -0.02, 'Source: NYC Open Data — Signal Studies [w76s-c5u4]',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_01a_request_volume_by_type.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    # Save underlying data table
    cb5_type_df = top_types.rename_axis('Request Type').reset_index(name='Requests')
    cb5_type_df = cb5_type_df.sort_values('Requests', ascending=False)
    cb5_type_df['Source Dataset'] = 'Signal Studies [w76s-c5u4]'
    cb5_type_df.to_csv(f'{OUTPUT_DIR}/table_01b_cb5_requests_by_type.csv', index=False)

    print("  Chart 01a saved.")


# ============================================================
# Chart 01z: Full History
# ============================================================

def chart_01z_request_volume_full(data):
    """Chart 1z: Request Volume by Borough — full history."""
    signal_studies = data['signal_studies']

    signal_capped = signal_studies[signal_studies['year'] <= LAST_COMPLETE_YEAR].copy()

    def normalize_borough(b):
        if pd.isna(b): return 'Unknown'
        b = str(b).strip()
        if b in ['Queens', 'Brooklyn', 'Manhattan', 'Bronx', 'Staten Island']:
            return b
        return 'Unknown'

    signal_capped['borough_clean'] = signal_capped['borough'].apply(normalize_borough)
    borough_counts = signal_capped['borough_clean'].value_counts().sort_values(ascending=True)

    fig, ax = plt.subplots(figsize=(10, 6))

    bars = ax.barh(borough_counts.index, borough_counts.values,
                   color=COLORS['primary'], edgecolor='black', zorder=3)
    for bar, val in zip(bars, borough_counts.values):
        ax.text(val + 200, bar.get_y() + bar.get_height()/2, f'{val:,}', va='center', fontsize=10)

    ax.set_xlabel('Number of Requests', fontweight='bold')
    min_yr = int(signal_capped['year'].min())
    ax.set_title(f'Citywide DOT Signal Study Requests by Borough\n(n={len(signal_capped):,}, {min_yr}–{LAST_COMPLETE_YEAR})', fontweight='bold', fontsize=12)
    ax.set_xlim(0, borough_counts.max() * 1.15)
    ax.yaxis.grid(False)

    fig.text(0.01, -0.02, 'Source: NYC Open Data — Signal Studies [w76s-c5u4]',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_01z_request_volume_full.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    borough_df = borough_counts.rename_axis('Borough').reset_index(name='Requests')
    borough_df = borough_df.sort_values('Requests', ascending=False)
    borough_df['Source Dataset'] = 'Signal Studies [w76s-c5u4]'
    borough_df.to_csv(f'{OUTPUT_DIR}/table_01z_requests_by_borough_full.csv', index=False)

    print("  Chart 01z saved.")


# ============================================================
# Chart 01bz: Full History Request Trends
# ============================================================

def chart_01bz_requests_by_year_full(data):
    """Chart 1bz: Request Trends — full history (Citywide + Queens lines)."""
    signal_studies = data['signal_studies']

    cw_yearly = signal_studies[signal_studies['year'].between(1996, LAST_COMPLETE_YEAR)].groupby('year').size()
    queens_yearly = signal_studies[
        (signal_studies['borough'] == 'Queens') & signal_studies['year'].between(1996, LAST_COMPLETE_YEAR)
    ].groupby('year').size()

    fig, ax = plt.subplots(figsize=(10, 6))

    ax.plot(cw_yearly.index, cw_yearly.values, marker='o', markersize=4,
            linewidth=2, color=COLORS['citywide'], label='Citywide', zorder=3)
    ax.plot(queens_yearly.index, queens_yearly.values, marker='s', markersize=4,
            linewidth=2, color=COLORS['primary'], label='Queens', zorder=3)
    ax.set_xlabel('Year', fontweight='bold')
    ax.set_ylabel('Number of Requests', fontweight='bold')
    ax.set_title(f'Citywide DOT Signal Study Requests by Year\n(n={cw_yearly.sum():,}, 1996–{LAST_COMPLETE_YEAR})', fontweight='bold', fontsize=12)
    ax.legend(loc='upper left', fontsize=10)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))

    fig.text(0.01, -0.02, 'Source: NYC Open Data — Signal Studies [w76s-c5u4]',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_01bz_requests_by_year_full.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    table = pd.DataFrame({'Year': cw_yearly.index, 'Citywide': cw_yearly.values,
                          'Queens': queens_yearly.reindex(cw_yearly.index, fill_value=0).values})
    table['Source Dataset'] = 'Signal Studies [w76s-c5u4]'
    table.to_csv(f'{OUTPUT_DIR}/table_01bz_requests_by_year_full.csv', index=False)

    print("  Chart 01bz saved.")


# ============================================================
# Chart 01b: Citywide and Queens Request Trends by Year (study window)
# ============================================================

def chart_01b_requests_by_year(data):
    """Chart 1b: Citywide and Queens Signal Study Request Trends."""
    signal_studies = data['signal_studies']

    cw_yearly = signal_studies[signal_studies['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)].groupby('year').size()
    queens_yearly = signal_studies[
        (signal_studies['borough'] == 'Queens') & signal_studies['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)
    ].groupby('year').size()

    fig, ax = plt.subplots(figsize=(10, 6))

    ax.plot(cw_yearly.index, cw_yearly.values, marker='o', markersize=5,
            linewidth=2, color=COLORS['citywide'], label='Citywide', zorder=3)
    ax.plot(queens_yearly.index, queens_yearly.values, marker='s', markersize=5,
            linewidth=2, color=COLORS['primary'], label='Queens', zorder=3)
    ax.set_xlabel('Year', fontweight='bold')
    ax.set_ylabel('Number of Requests', fontweight='bold')
    ax.set_title(f'Citywide Signal Study Requests by Year\n(n={cw_yearly.sum():,}, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR})', fontweight='bold', fontsize=12)
    ax.legend(loc='upper left', fontsize=10)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))

    fig.text(0.01, -0.02, 'Source: NYC Open Data — Signal Studies [w76s-c5u4]',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_01b_requests_by_year.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    left_df = pd.DataFrame({'Year': cw_yearly.index, 'Citywide': cw_yearly.values, 'Queens': queens_yearly.reindex(cw_yearly.index, fill_value=0).values})
    left_df['Source Dataset'] = 'Signal Studies [w76s-c5u4]'
    left_df.to_csv(f'{OUTPUT_DIR}/table_01b_requests_by_year.csv', index=False)

    print("  Chart 01b saved.")


# ============================================================
# Chart 01c: QCB5 Request Type Composition by Year
# ============================================================

def chart_01c_cb5_requests_by_type(data):
    """Chart 1c: QCB5 Signal Study Requests by Type (stacked bar)."""
    cb5_studies = data['cb5_studies']

    cb5_by_type_year = cb5_studies[cb5_studies['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)].copy()
    type_yearly = cb5_by_type_year.groupby(['year', 'requesttype']).size().unstack(fill_value=0)

    stack_order = ['Traffic Signal', 'All-Way Stop', 'Leading Pedestrian Interval',
                   'Left Turn Arrow/Signal', 'Accessible Pedestrian Signal']
    stack_colors = ['#2C5F8B', '#B8860B', '#4A7C59', '#B44040', '#999999']

    other_cols = [c for c in type_yearly.columns if c not in stack_order]
    if other_cols:
        type_yearly['Other'] = type_yearly[other_cols].sum(axis=1)
        stack_order.append('Other')
        stack_colors.append('#D4D4D4')

    years = type_yearly.index
    bottom = np.zeros(len(years))

    fig, ax = plt.subplots(figsize=(10, 6))

    from matplotlib.patches import Patch
    legend_handles = []

    for rtype, color in zip(stack_order, stack_colors):
        if rtype not in type_yearly.columns:
            continue
        vals = type_yearly[rtype].values
        bars = ax.bar(years, vals, bottom=bottom, color=color, edgecolor='black',
                      linewidth=0.5, zorder=3, label=rtype)
        if rtype == 'Accessible Pedestrian Signal':
            for bar in bars:
                bar.set_hatch('///')
            legend_handles.append(Patch(facecolor=color, edgecolor='black', hatch='///', label=rtype))
        else:
            legend_handles.append(Patch(facecolor=color, edgecolor='black', label=rtype))
        bottom += vals

    for i, yr in enumerate(years):
        total = int(bottom[i])
        ax.text(yr, total + 1.5, str(total), ha='center', va='bottom', fontsize=9, fontweight='bold')

    ax.set_xlabel('Year', fontweight='bold')
    ax.set_ylabel('Number of Requests', fontweight='bold')
    ax.set_title(f'QCB5 Signal Study Requests by Type\n(n={len(cb5_by_type_year):,}, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR})',
                 fontweight='bold', fontsize=12)
    ax.legend(handles=legend_handles, loc='upper right', fontsize=8, framealpha=0.9)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_ylim(0, bottom.max() * 1.12)
    ax.xaxis.grid(False)

    fig.text(0.01, -0.02, 'Source: NYC Open Data — Signal Studies [w76s-c5u4]',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_01c_cb5_requests_by_type.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    right_df = type_yearly[stack_order].copy()
    right_df['Total'] = right_df.sum(axis=1)
    right_df['Source Dataset'] = 'Signal Studies [w76s-c5u4]'
    right_df.index.name = 'Year'
    right_df.to_csv(f'{OUTPUT_DIR}/table_01c_cb5_requests_by_type_year.csv')

    print("  Chart 01c saved.")


# ============================================================
# Chart 01d: QCB5 Signal Study Outcomes: Denied and Approved
# ============================================================

def chart_01d_signal_outcomes(data):
    """Chart 01d: Queens CB 5 signal study outcomes across all three public closure statuses."""
    print("  Generating Chart 01d: Signal Study Outcomes...")

    cb5_closed_no_aps = data['cb5_closed_no_aps']
    sig = cb5_closed_no_aps[cb5_closed_no_aps['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]
    sig_denied = int((sig['outcome'] == 'denied').sum())
    sig_approved = int((sig['outcome'] == 'approved').sum())
    sig_completed = int((sig['outcome'] == 'completed_no_decision').sum())
    sig_explicit_n = sig_denied + sig_approved
    sig_closed_n = len(sig)

    fig, ax = plt.subplots(figsize=(10, 6))

    categories = ['Explicitly\ndenied', 'Explicitly\napproved', 'Completed\n(no public label)']
    bar_colors = [COLORS['denied'], COLORS['approved'], COLORS['neutral']]
    sig_vals = [sig_denied, sig_approved, sig_completed]

    bars = ax.bar(categories, sig_vals, color=bar_colors, edgecolor='black', zorder=3)
    for bar, val in zip(bars, sig_vals):
        ax.text(bar.get_x() + bar.get_width()/2, val + 3,
                str(val), ha='center', va='bottom', fontweight='bold', fontsize=11)

    sig_approval_rate = sig_approved / sig_explicit_n * 100 if sig_explicit_n > 0 else 0
    sig_denial_rate = sig_denied / sig_explicit_n * 100 if sig_explicit_n > 0 else 0
    ax.set_title(
        f'Queens CB 5 signal study outcomes by public status\n'
        f'(Excl. APS, n={sig_closed_n:,} closed studies, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR})',
        fontweight='bold', fontsize=12)
    ax.set_ylabel('Number of Requests', fontweight='bold')
    ax.set_ylim(0, max(sig_vals) * 1.2)
    ax.xaxis.grid(False)
    ax.annotate(
        f'Explicit decisions (n={sig_explicit_n:,}):\n'
        f'Denied: {sig_denial_rate:.1f}% | Approved: {sig_approval_rate:.1f}%\n'
        f'No public decision label: {sig_completed:,}',
        xy=(0.98, 0.95), xycoords='axes fraction', ha='right', va='top',
        fontsize=9.5, bbox=dict(boxstyle='round', facecolor='#F8F7F4',
                                edgecolor='#BAC6D3', alpha=0.95))

    fig.text(0.01, -0.04,
             'Source: NYC Open Data: Signal Studies (w76s-c5u4). "Completed (no public label)" reflects DOT status\n'
             '"Engineering Study Completed (Signals Engineering)", which covers LPI, Left Turn, and some Traffic Signal studies.',
             ha='left', fontsize=8.5, style='italic', color='#4D5E6D')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_01d_denied_vs_approved.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()
    print("  Chart 01d saved.")

    return sig_denied, sig_approved, sig_completed, sig_approval_rate


# ============================================================
# Chart 01e: Queens CB 5 Speed Bump Outcomes: Denied and Approved
# ============================================================

def chart_01e_srts_outcomes(data):
    """Chart 01e: Queens CB 5 speed bump outcomes, denied and approved."""
    print("  Generating Chart 01e: Speed Bump Outcomes...")

    cb5_srts = data['cb5_srts']
    srts = cb5_srts[cb5_srts['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]
    srts_denied = int((srts['segmentstatusdescription'] == 'Not Feasible').sum())
    srts_approved = int((srts['segmentstatusdescription'] == 'Feasible').sum())
    srts_n = srts_denied + srts_approved

    fig, ax = plt.subplots(figsize=(10, 6))

    categories = ['Denied', 'Approved']
    bar_colors = [COLORS['denied'], COLORS['approved']]
    srts_vals = [srts_denied, srts_approved]

    bars = ax.bar(categories, srts_vals, color=bar_colors, edgecolor='black', zorder=3)
    for bar, val in zip(bars, srts_vals):
        ax.text(bar.get_x() + bar.get_width()/2, val + 15,
                str(val), ha='center', va='bottom', fontweight='bold', fontsize=11)

    srts_approval_rate = srts_approved / srts_n * 100 if srts_n > 0 else 0
    ax.set_title(f'Queens CB 5 speed bump outcomes: denied and approved\n(n={srts_n:,}, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR})',
                 fontweight='bold', fontsize=12)
    ax.set_ylabel('Number of Requests', fontweight='bold')
    ax.xaxis.grid(False)
    ax.annotate(
        f'Approval rate: {srts_approval_rate:.1f}%',
        xy=(0.98, 0.95), xycoords='axes fraction', ha='right', va='top',
        fontsize=10, bbox=dict(boxstyle='round', facecolor='#F8F7F4',
                               edgecolor='#BAC6D3', alpha=0.95))

    fig.text(0.01, -0.02,
             'Source: NYC Open Data: Speed Reducer Tracking System (9n6h-pt9g)',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_01e_speed_bump_outcomes.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()
    print("  Chart 01e saved.")

    return srts_denied, srts_approved, srts_approval_rate


def save_table_01d(sig_denied, sig_approved, sig_completed, sig_approval_rate,
                   srts_denied, srts_approved, srts_approval_rate):
    """Save combined CSV for chart 01d/01e outcomes."""
    sig_denial_rate = sig_denied / (sig_denied + sig_approved) * 100 if (sig_denied + sig_approved) > 0 else 0
    srts_denial_rate = srts_denied / (srts_denied + srts_approved) * 100 if (srts_denied + srts_approved) > 0 else 0
    table_01d = pd.DataFrame([
        {'Dataset': 'Signal Studies (Excl. APS)', 'Period': f'{STUDY_START_YEAR}–{LAST_COMPLETE_YEAR}',
         'Denied': sig_denied, 'Approved': sig_approved,
         'Completed (No Public Decision)': sig_completed,
         'Denial Rate (%)': round(sig_denial_rate, 1),
         'Approval Rate (%)': round(sig_approval_rate, 1),
         'Source Dataset': 'Signal Studies (w76s-c5u4)'},
        {'Dataset': 'Speed Bumps', 'Period': f'{STUDY_START_YEAR}–{LAST_COMPLETE_YEAR}',
         'Denied': srts_denied, 'Approved': srts_approved,
         'Completed (No Public Decision)': 0,
         'Denial Rate (%)': round(srts_denial_rate, 1),
         'Approval Rate (%)': round(srts_approval_rate, 1),
         'Source Dataset': 'Speed Reducer Tracking System (9n6h-pt9g)'},
    ])
    table_01d.to_csv(f'{OUTPUT_DIR}/table_01d_denied_vs_approved.csv', index=False)


# ============================================================
# Chart 02: Denial Rates by Borough
# ============================================================

def chart_02_denial_rates_by_borough(data):
    """Chart 2: Denial Rates by Borough."""
    signal_resolved_no_aps = data['signal_resolved_no_aps']

    signal_recent = signal_resolved_no_aps[signal_resolved_no_aps['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]

    five_boroughs = ['Bronx', 'Brooklyn', 'Manhattan', 'Queens', 'Staten Island']
    signal_five = signal_recent[signal_recent['borough'].isin(five_boroughs)]
    borough_stats = signal_five.groupby('borough').agg({
        'outcome': ['count', lambda x: (x == 'denied').sum()]
    })
    borough_stats.columns = ['total', 'denied']
    borough_stats['denial_rate'] = borough_stats['denied'] / borough_stats['total'] * 100
    borough_stats = borough_stats.sort_values('denial_rate', ascending=True)

    cw_denial_rate = (signal_recent['outcome'] == 'denied').sum() / len(signal_recent) * 100

    fig, ax = plt.subplots(figsize=(10, 6))

    colors = [COLORS['primary'] if b != 'Queens' else '#1B3F5E' for b in borough_stats.index]
    bars = ax.barh(borough_stats.index, borough_stats['denial_rate'], color=colors, edgecolor='black', zorder=3)

    for bar, rate in zip(bars, borough_stats['denial_rate']):
        ax.text(bar.get_width() + 0.5, bar.get_y() + bar.get_height()/2,
                f'{rate:.1f}%', va='center', ha='left', fontsize=10)

    ax.axvline(x=cw_denial_rate, color=COLORS['denied'], linestyle='--', linewidth=1.5, zorder=4)
    ax.text(cw_denial_rate + 0.5, len(borough_stats) - 0.5, f'Citywide: {cw_denial_rate:.1f}%',
            fontsize=9, color=COLORS['denied'])

    ax.set_xlabel('Explicit Denial Rate (%)', fontweight='bold')
    ax.set_title(f'DOT explicit signal study denial rates by borough\n(Excl. APS & unlabeled closures, n={len(signal_five):,}, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR})',
                 fontweight='bold', fontsize=11.5)
    ax.set_xlim(0, 100)
    ax.yaxis.grid(False)

    fig.text(0.01, -0.02, 'Source: NYC Open Data: Signal Studies (w76s-c5u4)',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_02_denial_rates_by_borough.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    table_02 = borough_stats[['total', 'denied', 'denial_rate']].copy()
    table_02.columns = ['Total Resolved', 'Denied', 'Denial Rate (%)']
    table_02 = table_02.sort_values('Denial Rate (%)', ascending=False)
    table_02.loc['Citywide'] = [len(signal_recent), (signal_recent['outcome'] == 'denied').sum(), cw_denial_rate]
    table_02['Total Resolved'] = table_02['Total Resolved'].astype(int)
    table_02['Denied'] = table_02['Denied'].astype(int)
    table_02['Denial Rate (%)'] = table_02['Denial Rate (%)'].round(1)
    table_02['Source Dataset'] = 'Signal Studies [w76s-c5u4]'
    table_02.index.name = 'Borough'
    table_02.to_csv(f'{OUTPUT_DIR}/table_02_denial_rates_by_borough.csv')

    print("  Chart 02 saved.")


# ============================================================
# Year-over-Year Helpers
# ============================================================

def _compute_yoy_data(data, year_min, year_max):
    """Shared helper: compute year-over-year stats for signal studies and speed bumps."""
    cb5_no_aps = data['cb5_no_aps']
    signal_no_aps = data['signal_no_aps']
    cb5_resolved_no_aps = data['cb5_resolved_no_aps']
    signal_resolved_no_aps = data['signal_resolved_no_aps']
    cb5_srts = data['cb5_srts']
    srts_resolved = data['srts_resolved']

    def _agg_signal(df_all, df_resolved, lo, hi):
        vol = df_all.groupby('year').size().rename('total')
        comp = df_all[df_all['outcome'] == 'completed_no_decision'].groupby('year').size().rename('completed_no_decision')
        res = df_resolved.groupby('year').agg({
            'outcome': ['count', lambda x: (x == 'denied').sum()]
        })
        res.columns = ['resolved', 'denied']
        res['denial_rate'] = res['denied'] / res['resolved'] * 100
        yearly = pd.concat([vol, res, comp], axis=1).fillna(0)
        return yearly[(yearly.index >= lo) & (yearly.index <= hi)]

    def _agg_srts(df, lo, hi):
        yearly = df.groupby('year').agg({
            'projectcode': 'count',
            'segmentstatusdescription': lambda x: (x == 'Not Feasible').sum()
        }).rename(columns={'projectcode': 'total', 'segmentstatusdescription': 'denied'})
        yearly['denial_rate'] = yearly['denied'] / yearly['total'] * 100
        return yearly[(yearly.index >= lo) & (yearly.index <= hi)]

    sig_lo = max(year_min, STUDY_START_YEAR)
    return {
        'cb5_sig': _agg_signal(cb5_no_aps, cb5_resolved_no_aps, sig_lo, year_max),
        'cw_sig': _agg_signal(signal_no_aps, signal_resolved_no_aps, sig_lo, year_max),
        'cb5_srts': _agg_srts(cb5_srts, year_min, year_max),
        'cw_srts': _agg_srts(srts_resolved, year_min, year_max),
    }


def _save_yoy_tables(yoy, prefix):
    """Save CSV tables for year-over-year data."""
    cb5_sig = yoy['cb5_sig']
    cw_sig = yoy['cw_sig']
    cb5_srts = yoy['cb5_srts']
    cw_srts = yoy['cw_srts']

    def _finalize_yoy_table(table, source):
        table = table.copy()
        rate_cols = [col for col in table.columns if 'Rate' in col]
        count_cols = [col for col in table.columns if col not in rate_cols]
        for col in rate_cols:
            table[col] = table[col].round(1)
        for col in count_cols:
            table[col] = table[col].round().astype('Int64')
        table['Source Dataset'] = source
        table.index = table.index.astype(int)
        table.index.name = 'Year'
        return table

    sig_table = pd.merge(
        cb5_sig[['total', 'resolved', 'denied', 'completed_no_decision', 'denial_rate']].rename(columns={
            'total': 'CB5 Total',
            'resolved': 'CB5 Explicit Decisions',
            'denied': 'CB5 Denied',
            'completed_no_decision': 'CB5 Completed (No Label)',
            'denial_rate': 'CB5 Explicit Denial Rate (%)',
        }),
        cw_sig[['total', 'resolved', 'denied', 'completed_no_decision', 'denial_rate']].rename(columns={
            'total': 'CW Total',
            'resolved': 'CW Explicit Decisions',
            'denied': 'CW Denied',
            'completed_no_decision': 'CW Completed (No Label)',
            'denial_rate': 'CW Explicit Denial Rate (%)',
        }),
        left_index=True, right_index=True, how='outer'
    )
    sig_table = _finalize_yoy_table(sig_table, 'Signal Studies (w76s-c5u4)')
    sig_table.to_csv(f'{OUTPUT_DIR}/{prefix}_signal.csv')

    srts_table = pd.merge(
        cb5_srts[['total', 'denied', 'denial_rate']].rename(columns={'total': 'CB5 Total', 'denied': 'CB5 Denied', 'denial_rate': 'CB5 Denial Rate (%)'}),
        cw_srts[['total', 'denied', 'denial_rate']].rename(columns={'total': 'CW Total', 'denied': 'CW Denied', 'denial_rate': 'CW Denial Rate (%)'}),
        left_index=True, right_index=True, how='outer'
    )
    srts_table = _finalize_yoy_table(srts_table, 'Speed Reducer Tracking System (9n6h-pt9g)')
    srts_table.to_csv(f'{OUTPUT_DIR}/{prefix}_srts.csv')


# ============================================================
# Chart 03a: QCB5 Signal Study Request Volume by Year
# ============================================================

def chart_03a_signal_volume(data):
    """Chart 03a: QCB5 Signal Study Request Volume by Year."""
    yoy = _compute_yoy_data(data, STUDY_START_YEAR, LAST_COMPLETE_YEAR)
    cb5_sig = yoy['cb5_sig']

    fig, ax = plt.subplots(figsize=(10, 6))

    bars = ax.bar(cb5_sig.index, cb5_sig['total'], color=COLORS['primary'], edgecolor='black', zorder=3)
    for bar, val in zip(bars, cb5_sig['total'].astype(int)):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1,
                str(val), ha='center', va='bottom', fontsize=9, fontweight='bold')

    ax.set_title(f'QCB5 Signal Study Request Volume by Year\n(Excl. APS, n={int(cb5_sig["total"].sum()):,}, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR})', fontweight='bold', fontsize=12)
    ax.set_xlabel('Year')
    ax.set_ylabel('Number of Requests')
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.xaxis.grid(False)
    ax.set_ylim(0, cb5_sig['total'].max() * 1.15)

    fig.text(0.01, -0.02, 'Source: NYC Open Data — Signal Studies [w76s-c5u4]',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_03a_signal_volume.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    _save_yoy_tables(yoy, 'table_03_year_over_year_trends')
    print("  Chart 03a saved.")


# ============================================================
# Chart 03b: QCB5 Signal Study Denial Rates by Year
# ============================================================

def chart_03b_signal_denial_rates(data):
    """Chart 03b: Queens CB 5 and citywide explicit signal study denial rates by year."""
    yoy = _compute_yoy_data(data, STUDY_START_YEAR, LAST_COMPLETE_YEAR)
    cb5_sig = yoy['cb5_sig']
    cw_sig = yoy['cw_sig']

    fig, ax = plt.subplots(figsize=(10, 6))

    ax.plot(cb5_sig.index, cb5_sig['denial_rate'], marker='o', linewidth=2,
            color=COLORS['primary'], label='Queens CB 5', zorder=3)
    ax.plot(cw_sig.index, cw_sig['denial_rate'], marker='s', linewidth=2,
            color=COLORS['citywide'], linestyle='--', label='Citywide', zorder=3)

    sig_avg_rate = cb5_sig['denied'].sum() / cb5_sig['resolved'].sum() * 100
    ax.axhline(y=sig_avg_rate, color=COLORS['denied'], linestyle=':', linewidth=1.4,
               alpha=0.85, zorder=2, label=f'Queens CB 5 6-yr avg ({sig_avg_rate:.1f}%)')

    ax.set_title(
        f'Queens CB 5 and citywide explicit signal study denial rates by year\n'
        f'(Excl. APS & unlabeled Signals Engineering closures, n={int(cb5_sig["resolved"].sum()):,} explicit decisions, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR})',
        fontweight='bold', fontsize=11.5)
    ax.set_xlabel('Year')
    ax.set_ylabel('Explicit Denial Rate (%)')
    ax.legend(loc='lower right')

    all_rates = pd.concat([cb5_sig['denial_rate'], cw_sig['denial_rate']]).dropna()
    rate_floor = max(0, int(all_rates.min() // 10) * 10 - 10)
    ax.set_ylim(rate_floor, 105)
    ax.set_yticks(list(range(rate_floor, 101, 10)))
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))

    fig.text(0.01, -0.02, 'Source: NYC Open Data: Signal Studies (w76s-c5u4) | Explicit Study Request Denials divided by explicit approvals + denials',
             ha='left', fontsize=8.5, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_03b_signal_denial_rates.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()
    print("  Chart 03b saved.")


# ============================================================
# Chart 03c: QCB5 Speed Bump Request Volume by Year
# ============================================================

def chart_03c_srts_volume(data):
    """Chart 03c: QCB5 Speed Bump Request Volume by Year."""
    yoy = _compute_yoy_data(data, STUDY_START_YEAR, LAST_COMPLETE_YEAR)
    cb5_srts = yoy['cb5_srts']

    fig, ax = plt.subplots(figsize=(10, 6))

    bars = ax.bar(cb5_srts.index, cb5_srts['total'], color=COLORS['primary'], edgecolor='black', zorder=3)
    for bar, val in zip(bars, cb5_srts['total'].astype(int)):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1,
                str(val), ha='center', va='bottom', fontsize=9, fontweight='bold')

    ax.set_title(f'QCB5 Speed Bump Request Volume by Year\n(n={int(cb5_srts["total"].sum()):,}, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR})', fontweight='bold', fontsize=12)
    ax.set_xlabel('Year')
    ax.set_ylabel('Number of Requests')
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.xaxis.grid(False)
    ax.set_ylim(0, cb5_srts['total'].max() * 1.15)

    fig.text(0.01, -0.02, 'Source: NYC Open Data — Speed Reducer Tracking System [9n6h-pt9g]',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_03c_srts_volume.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()
    print("  Chart 03c saved.")


# ============================================================
# Chart 03d: QCB5 Speed Bump Denial Rates by Year
# ============================================================

def chart_03d_srts_denial_rates(data):
    """Chart 03d: Queens CB 5 and citywide speed bump denial rates by year."""
    yoy = _compute_yoy_data(data, STUDY_START_YEAR, LAST_COMPLETE_YEAR)
    cb5_srts = yoy['cb5_srts']
    cw_srts = yoy['cw_srts']

    fig, ax = plt.subplots(figsize=(10, 6))

    ax.plot(cb5_srts.index, cb5_srts['denial_rate'], marker='o', linewidth=2,
            color=COLORS['primary'], label='Queens CB 5', zorder=3)
    ax.plot(cw_srts.index, cw_srts['denial_rate'], marker='s', linewidth=2,
            color=COLORS['citywide'], linestyle='--', label='Citywide', zorder=3)

    srts_avg_rate = cb5_srts['denied'].sum() / cb5_srts['total'].sum() * 100
    ax.axhline(y=srts_avg_rate, color=COLORS['denied'], linestyle=':', linewidth=1.4,
               alpha=0.85, zorder=2, label=f'Queens CB 5 6-yr avg ({srts_avg_rate:.1f}%)')

    ax.set_title(f'Queens CB 5 and citywide speed bump denial rates by year\n(n={int(cb5_srts["total"].sum()):,}, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR})', fontweight='bold', fontsize=12)
    ax.set_xlabel('Year')
    ax.set_ylabel('Denial Rate (%)')
    ax.legend(loc='lower right')

    all_rates = pd.concat([cb5_srts['denial_rate'], cw_srts['denial_rate']]).dropna()
    rate_floor = max(0, int(all_rates.min() // 10) * 10)
    ax.set_ylim(rate_floor, 105)
    ax.set_yticks(list(range(rate_floor, 101, 10)))
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))

    fig.text(0.01, -0.02, 'Source: NYC Open Data: Speed Reducer Tracking System (9n6h-pt9g)',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_03d_srts_denial_rates.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()
    print("  Chart 03d saved.")


# ============================================================
# Chart 03z: Year-over-Year Full History (combined — unchanged)
# ============================================================

def _draw_yoy_chart(yoy, filename, suptitle_suffix, sig_year_label, srts_year_label):
    """Shared helper: draw the 4-panel year-over-year chart (z-series only)."""
    cb5_sig = yoy['cb5_sig']
    cw_sig = yoy['cw_sig']
    cb5_srts = yoy['cb5_srts']
    cw_srts = yoy['cw_srts']

    fig, axes = plt.subplots(2, 2, figsize=(14, 10))

    all_rates = pd.concat([
        cb5_sig['denial_rate'], cw_sig['denial_rate'],
        cb5_srts['denial_rate'], cw_srts['denial_rate']
    ]).dropna()
    rate_floor = max(0, int(all_rates.min() // 10) * 10)
    rate_ticks = list(range(rate_floor, 101, 10))

    # Top left: CB5 Signal Study Volume
    bars_sig = axes[0, 0].bar(cb5_sig.index, cb5_sig['total'], color=COLORS['primary'], edgecolor='black', zorder=3)
    for bar, val in zip(bars_sig, cb5_sig['total'].astype(int)):
        axes[0, 0].text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1,
                         str(val), ha='center', va='bottom', fontsize=9, fontweight='bold')
    axes[0, 0].set_title(f'QCB5 Signal Study Requests\n(Excl. APS, n={int(cb5_sig["total"].sum()):,}, {sig_year_label})', fontweight='bold')
    axes[0, 0].set_xlabel('Year')
    axes[0, 0].set_ylabel('Number of Requests')
    axes[0, 0].xaxis.set_major_locator(MaxNLocator(integer=True))
    axes[0, 0].xaxis.grid(False)
    axes[0, 0].set_ylim(0, cb5_sig['total'].max() * 1.15)

    # Top right: Signal Study Denial Rates
    axes[0, 1].plot(cb5_sig.index, cb5_sig['denial_rate'], marker='o', linewidth=2,
                    color=COLORS['primary'], label='QCB5', zorder=3)
    axes[0, 1].plot(cw_sig.index, cw_sig['denial_rate'], marker='s', linewidth=2,
                    color=COLORS['citywide'], linestyle='--', label='Citywide', zorder=3)
    sig_avg_rate = cb5_sig['denied'].sum() / cb5_sig['resolved'].sum() * 100
    axes[0, 1].axhline(y=sig_avg_rate, color=COLORS['denied'], linestyle=':', linewidth=1.2, alpha=0.7, zorder=2)
    axes[0, 1].text(cb5_sig.index.min() - 0.1, sig_avg_rate + 1.2,
                     f'QCB5 Avg {sig_avg_rate:.0f}%', fontsize=8, color=COLORS['denied'], ha='left')
    axes[0, 1].set_title(f'QCB5 Signal Study Denial Rates\n(Excl. APS, n={int(cb5_sig["total"].sum()):,}, {sig_year_label})', fontweight='bold')
    axes[0, 1].set_xlabel('Year')
    axes[0, 1].set_ylabel('Denial Rate (%)')
    axes[0, 1].legend(loc='lower right')
    axes[0, 1].set_ylim(rate_floor, 105)
    axes[0, 1].set_yticks(rate_ticks)
    axes[0, 1].xaxis.set_major_locator(MaxNLocator(integer=True))

    # Bottom left: CB5 Speed Bump Volume
    bars_srts = axes[1, 0].bar(cb5_srts.index, cb5_srts['total'], color=COLORS['primary'], edgecolor='black', zorder=3)
    for bar, val in zip(bars_srts, cb5_srts['total'].astype(int)):
        axes[1, 0].text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1,
                         str(val), ha='center', va='bottom', fontsize=9, fontweight='bold')
    axes[1, 0].set_title(f'QCB5 Speed Bump Requests\n(n={int(cb5_srts["total"].sum()):,}, {srts_year_label})', fontweight='bold')
    axes[1, 0].set_xlabel('Year')
    axes[1, 0].set_ylabel('Number of Requests')
    axes[1, 0].xaxis.set_major_locator(MaxNLocator(integer=True))
    axes[1, 0].xaxis.grid(False)
    axes[1, 0].set_ylim(0, cb5_srts['total'].max() * 1.15)

    # Bottom right: Speed Bump Denial Rates
    axes[1, 1].plot(cb5_srts.index, cb5_srts['denial_rate'], marker='o', linewidth=2,
                    color=COLORS['primary'], label='QCB5', zorder=3)
    axes[1, 1].plot(cw_srts.index, cw_srts['denial_rate'], marker='s', linewidth=2,
                    color=COLORS['citywide'], linestyle='--', label='Citywide', zorder=3)
    srts_avg_rate = cb5_srts['denied'].sum() / cb5_srts['total'].sum() * 100
    axes[1, 1].axhline(y=srts_avg_rate, color=COLORS['denied'], linestyle=':', linewidth=1.2, alpha=0.7, zorder=2)
    axes[1, 1].text(cb5_srts.index.min() - 0.1, srts_avg_rate + 1.2,
                     f'QCB5 Avg {srts_avg_rate:.0f}%', fontsize=8, color=COLORS['denied'], ha='left')
    axes[1, 1].set_title(f'QCB5 Speed Bump Denial Rates\n(n={int(cb5_srts["total"].sum()):,}, {srts_year_label})', fontweight='bold')
    axes[1, 1].set_xlabel('Year')
    axes[1, 1].set_ylabel('Denial Rate (%)')
    axes[1, 1].legend(loc='lower right')
    axes[1, 1].set_ylim(rate_floor, 105)
    axes[1, 1].set_yticks(rate_ticks)
    axes[1, 1].xaxis.set_major_locator(MaxNLocator(integer=True))

    fig.suptitle(f'Year-over-Year Analysis: QCB5 Safety Infrastructure Requests, {srts_year_label}',
                 fontweight='bold', fontsize=14, y=1.02)
    fig.text(0.01, -0.02, 'Source: NYC Open Data — Signal Studies [w76s-c5u4], Speed Reducer Tracking System [9n6h-pt9g]',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/{filename}.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    _save_yoy_tables(yoy, filename.replace("chart_", "table_"))


def chart_03z_year_over_year_full(data):
    """Chart 3z: Year-over-Year Trends — full history."""
    yoy = _compute_yoy_data(data, 1999, LAST_COMPLETE_YEAR)
    _draw_yoy_chart(yoy, 'chart_03z_year_over_year_full', '',
                    f'{STUDY_START_YEAR}–{LAST_COMPLETE_YEAR}', f'1999–{LAST_COMPLETE_YEAR}')
    print("  Chart 03z saved.")


# ============================================================
# Chart 04: Denial Rates by Request Type
# ============================================================

def chart_04_denial_rates_by_type(data):
    """Chart 4: Explicit DOT denial rates by request type (Queens CB 5 and citywide)."""
    cb5_resolved_no_aps = data['cb5_resolved_no_aps']
    signal_resolved_no_aps = data['signal_resolved_no_aps']
    cb5_closed_no_aps = data['cb5_closed_no_aps']
    signal_closed_no_aps = data['signal_closed_no_aps']
    cb5_srts = data['cb5_srts']
    srts_resolved = data['srts_resolved']

    cb5_recent = cb5_resolved_no_aps[cb5_resolved_no_aps['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]
    cw_recent = signal_resolved_no_aps[signal_resolved_no_aps['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]
    cb5_closed_recent = cb5_closed_no_aps[cb5_closed_no_aps['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]
    cw_closed_recent = signal_closed_no_aps[signal_closed_no_aps['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]
    cb5_srts_recent = cb5_srts[cb5_srts['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]
    srts_recent = srts_resolved[srts_resolved['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]

    signal_types = ['Traffic Signal', 'All-Way Stop', 'Left Turn Arrow/Signal', 'Leading Pedestrian Interval']

    table_rows = []
    plot_types = []
    plot_cb5_rates = []
    plot_cw_rates = []
    plot_cb5_ns = []
    plot_cw_ns = []

    for rtype in signal_types:
        cb5_exp = cb5_recent[cb5_recent['requesttype'] == rtype]
        cw_exp = cw_recent[cw_recent['requesttype'] == rtype]
        cb5_neu = int((cb5_closed_recent[(cb5_closed_recent['requesttype'] == rtype)]['outcome'] == 'completed_no_decision').sum())
        cw_neu = int((cw_closed_recent[(cw_closed_recent['requesttype'] == rtype)]['outcome'] == 'completed_no_decision').sum())

        cb5_rate = round((cb5_exp['outcome'] == 'denied').sum() / len(cb5_exp) * 100, 1) if len(cb5_exp) > 0 else np.nan
        cw_rate = round((cw_exp['outcome'] == 'denied').sum() / len(cw_exp) * 100, 1) if len(cw_exp) > 0 else np.nan

        table_rows.append({
            'Request Type': rtype,
            'CB5 Explicit Decisions': len(cb5_exp),
            'CB5 Denial Rate (%)': cb5_rate,
            'CB5 Completed (No Public Decision)': cb5_neu,
            'Citywide Explicit Decisions': len(cw_exp),
            'Citywide Denial Rate (%)': cw_rate,
            'Citywide Completed (No Public Decision)': cw_neu,
            'Source Dataset': 'Signal Studies (w76s-c5u4)',
        })
        if len(cb5_exp) > 0 or len(cw_exp) > 0:
            plot_types.append(rtype)
            plot_cb5_rates.append(0.0 if pd.isna(cb5_rate) else cb5_rate)
            plot_cw_rates.append(0.0 if pd.isna(cw_rate) else cw_rate)
            plot_cb5_ns.append(len(cb5_exp))
            plot_cw_ns.append(len(cw_exp))

    cb5_srts_rate = round((cb5_srts_recent['segmentstatusdescription'] == 'Not Feasible').sum() / len(cb5_srts_recent) * 100, 1)
    cw_srts_rate = round((srts_recent['segmentstatusdescription'] == 'Not Feasible').sum() / len(srts_recent) * 100, 1)
    table_rows.append({
        'Request Type': 'Speed Bumps',
        'CB5 Explicit Decisions': len(cb5_srts_recent),
        'CB5 Denial Rate (%)': cb5_srts_rate,
        'CB5 Completed (No Public Decision)': 0,
        'Citywide Explicit Decisions': len(srts_recent),
        'Citywide Denial Rate (%)': cw_srts_rate,
        'Citywide Completed (No Public Decision)': 0,
        'Source Dataset': 'Speed Reducer Tracking System (9n6h-pt9g)',
    })
    plot_types.append('Speed Bumps')
    plot_cb5_rates.append(cb5_srts_rate)
    plot_cw_rates.append(cw_srts_rate)
    plot_cb5_ns.append(len(cb5_srts_recent))
    plot_cw_ns.append(len(srts_recent))

    # Build chart for types with explicit public approval/denial outcomes
    fig, ax = plt.subplots(figsize=(10, 6))

    x = np.arange(len(plot_types))
    width = 0.35

    bars1 = ax.bar(x - width/2, plot_cb5_rates, width, label='Queens CB 5', color=COLORS['primary'], edgecolor='black', zorder=3)
    bars2 = ax.bar(x + width/2, plot_cw_rates, width, label='Citywide', color=COLORS['citywide'], edgecolor='black', zorder=3)

    for bar, rate in zip(bars1, plot_cb5_rates):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1, f'{rate:.1f}%',
                ha='center', va='bottom', fontsize=9, fontweight='bold')
    for bar, rate in zip(bars2, plot_cw_rates):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1, f'{rate:.1f}%',
                ha='center', va='bottom', fontsize=9, fontweight='bold')

    lt_row = next(r for r in table_rows if r['Request Type'] == 'Left Turn Arrow/Signal')
    lpi_row = next(r for r in table_rows if r['Request Type'] == 'Leading Pedestrian Interval')

    ax.set_ylabel('Explicit Denial Rate (%)', fontweight='bold')
    ax.set_title(
        f'DOT explicit denial rates by request type: Queens CB 5 and citywide\n'
        f'(Excl. APS & unlabeled Signals Engineering closures, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR})',
        fontweight='bold', fontsize=11.5)
    ax.set_xticks(x)
    xlabels = [f'{t}\n(n={plot_cb5_ns[i]:,} / {plot_cw_ns[i]:,})' for i, t in enumerate(plot_types)]
    ax.set_xticklabels(xlabels, fontsize=9.5)
    ax.legend(loc='upper left')
    ax.set_ylim(0, 114)
    ax.xaxis.grid(False)

    fig.text(
        0.01, -0.05,
        f'Source: NYC Open Data: Signal Studies (w76s-c5u4), Speed Reducer Tracking System (9n6h-pt9g).\n'
        f'Note: Left Turn ({lt_row["CB5 Completed (No Public Decision)"]} CB 5 / {lt_row["Citywide Completed (No Public Decision)"]:,} citywide) and '
        f'LPI ({lpi_row["CB5 Completed (No Public Decision)"]} CB 5 / {lpi_row["Citywide Completed (No Public Decision)"]:,} citywide) close exclusively '
        f'under "Engineering Study Completed" with no public approval/denial label.',
        ha='left', fontsize=8.5, style='italic', color='#4D5E6D',
    )

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_04_denial_rates_by_request_type.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    table_04 = pd.DataFrame(table_rows)
    table_04.to_csv(f'{OUTPUT_DIR}/table_04_denial_rates_by_type.csv', index=False)

    print("  Chart 04 saved.")


# ============================================================
# SRTS Denial Reason Categorization
# ============================================================

def _categorize_srts_denial(reason):
    """Shared helper: categorize speed bump denial reasons."""
    if pd.isna(reason): return 'Not Specified'
    r = str(reason).lower()
    if 'speed' in r and ('below' in r or 'radar' in r): return 'Speed < 30 mph'
    if 'driveway' in r or 'curb cut' in r: return 'Driveways'
    if 'street too short' in r or 'block' in r: return 'Street Too Short'
    if 'stop control' in r: return 'Stop Controls'
    if 'bus' in r: return 'Bus Route'
    if 'camera' in r: return 'Near Speed Camera'
    return 'Other'


# ============================================================
# Chart 05a: Speed Bump Denial Rates by Queens Community Board
# ============================================================

def chart_05a_queens_cb_denial_rates(data):
    """Chart 05a: Speed Bump Denial Rates by Queens Community Board."""
    srts_resolved = data['srts_resolved']
    cb5_srts = data['cb5_srts']

    srts_recent = srts_resolved[srts_resolved['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]
    queens_srts = srts_recent[srts_recent['borough'] == 'Queens'].copy()
    queens_srts['cb_num'] = pd.to_numeric(queens_srts['cb'], errors='coerce')
    cb5_recent = cb5_srts[cb5_srts['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]

    cb_stats = queens_srts.groupby('cb_num').agg({
        'projectcode': 'count',
        'segmentstatusdescription': lambda x: (x == 'Not Feasible').sum()
    }).rename(columns={'projectcode': 'total', 'segmentstatusdescription': 'denied'})
    # Replace CB5's cb-code row with the project-standard polygon-filtered CB5 universe.
    cb_stats.loc[405, 'total'] = len(cb5_recent)
    cb_stats.loc[405, 'denied'] = (cb5_recent['segmentstatusdescription'] == 'Not Feasible').sum()
    cb_stats['denial_rate'] = cb_stats['denied'] / cb_stats['total'] * 100
    cb_stats = cb_stats[cb_stats['total'] >= 50]
    cb_stats = cb_stats.sort_values('denial_rate', ascending=True)

    queens_denial_rate = (queens_srts['segmentstatusdescription'] == 'Not Feasible').sum() / len(queens_srts) * 100

    fig, ax = plt.subplots(figsize=(10, 6))

    cb_labels = [f'CB{int(cb)-400}' for cb in cb_stats.index]
    colors = [COLORS['primary'] if cb != 405 else '#1B3F5E' for cb in cb_stats.index]

    bars = ax.barh(cb_labels, cb_stats['denial_rate'], color=colors, edgecolor='black', zorder=2)

    label_x = 101
    for bar, rate in zip(bars, cb_stats['denial_rate']):
        ax.text(label_x, bar.get_y() + bar.get_height()/2,
                f'{rate:.0f}%', va='center', ha='left', fontsize=9)

    ax.axvline(x=queens_denial_rate, color=COLORS['denied'], linestyle='--', linewidth=1.5, zorder=4)
    ax.set_ylim(-1.15, len(cb_labels) - 0.25)
    ax.text(queens_denial_rate - 1.5, -0.82, f'Queens Avg {queens_denial_rate:.1f}%',
            ha='right', va='center', fontsize=8.5, fontweight='bold', color=COLORS['denied'])

    ax.set_xlabel('Denial Rate (%)', fontweight='bold')
    ax.set_title(f'Speed Bump Denial Rates by Queens Community Board\n(n={len(queens_srts):,}, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR})', fontweight='bold', fontsize=12)
    ax.set_xlim(0, 112)
    ax.yaxis.grid(False)

    fig.text(0.01, -0.02, 'Source: NYC Open Data — Speed Reducer Tracking System [9n6h-pt9g] | CB5 uses polygon filter; other Queens CBs use SRTS cb field',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_05a_queens_cb_denial_rates.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    cb_table = cb_stats[['total', 'denied', 'denial_rate']].copy()
    cb_table['Geography Method'] = [
        'CB5 polygon filter' if int(cb) == 405 else 'SRTS cb field'
        for cb in cb_table.index
    ]
    cb_table.index = [f'CB{int(cb)-400}' for cb in cb_table.index]
    cb_table = cb_table.rename(columns={
        'total': 'Total',
        'denied': 'Denied',
        'denial_rate': 'Denial Rate (%)',
    })
    cb_table['Denial Rate (%)'] = cb_table['Denial Rate (%)'].round(1)
    cb_table = cb_table.sort_values('Denial Rate (%)', ascending=False)
    cb_table['Source Dataset'] = 'Speed Reducer Tracking System [9n6h-pt9g]'
    cb_table.index.name = 'Community Board'
    cb_table.to_csv(f'{OUTPUT_DIR}/table_05a_queens_cb_denial_rates.csv')

    print("  Chart 05a saved.")


# ============================================================
# Chart 05b: QCB5 Speed Bump Denial Reasons
# ============================================================

def chart_05b_denial_reasons(data):
    """Chart 05b: QCB5 Speed Bump Denial Reasons."""
    cb5_srts = data['cb5_srts']
    cb5_recent = cb5_srts[cb5_srts['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]
    cb5_denied = cb5_recent[cb5_recent['segmentstatusdescription'] == 'Not Feasible'].copy()
    cb5_denied['reason_cat'] = cb5_denied['denialreason'].apply(_categorize_srts_denial)
    reason_counts = cb5_denied['reason_cat'].value_counts().sort_values(ascending=True)

    fig, ax = plt.subplots(figsize=(10, 6))

    reason_colors = [COLORS['denied']] * len(reason_counts)
    bars = ax.barh(reason_counts.index, reason_counts.values,
                   color=reason_colors, edgecolor='black', zorder=3)

    for bar, val in zip(bars, reason_counts.values):
        pct = val / reason_counts.sum() * 100
        ax.text(val + 2, bar.get_y() + bar.get_height()/2, f'{pct:.0f}%', va='center', fontsize=9)

    ax.set_xlabel('Number of Denials', fontweight='bold')
    ax.set_title(f'Queens CB 5 speed bump denial reasons\n(n={len(cb5_denied):,}, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR})', fontweight='bold', fontsize=12)
    ax.set_xlim(0, reason_counts.max() * 1.15)
    ax.yaxis.grid(False)

    fig.text(0.01, -0.05,
             'Source: NYC Open Data: Speed Reducer Tracking System (9n6h-pt9g)\n'
             'Note: "Speed < 30 mph" reflects DOT measured 85th-percentile radar travel speed below 30 mph, not the 25 mph posted speed limit.',
             ha='left', fontsize=8.5, style='italic', color='#4D5E6D')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_05b_denial_reasons.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    reason_df = reason_counts.rename_axis('Reason').reset_index(name='Count')
    reason_df['Percent'] = (reason_df['Count'] / reason_df['Count'].sum() * 100).round(1)
    reason_df = reason_df.sort_values('Count', ascending=False)
    reason_df['Source Dataset'] = 'Speed Reducer Tracking System [9n6h-pt9g]'
    reason_df.to_csv(f'{OUTPUT_DIR}/table_05b_cb5_denial_reasons.csv', index=False)

    print("  Chart 05b saved.")


# ============================================================
# Chart 05c: QCB5 Speed Bump Denial Reasons by Year
# ============================================================

def chart_05c_denial_reasons_by_year(data):
    """Chart 05c: QCB5 Speed Bump Denial Reasons by Year."""
    cb5_srts = data['cb5_srts']

    cb5_all_denied = cb5_srts[cb5_srts['segmentstatusdescription'] == 'Not Feasible'].copy()
    cb5_all_denied['reason_cat'] = cb5_all_denied['denialreason'].apply(_categorize_srts_denial)
    cb5_all_denied_recent = cb5_all_denied[cb5_all_denied['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]
    reason_by_year = cb5_all_denied_recent.groupby(['year', 'reason_cat']).size().unstack(fill_value=0)

    speed_col = 'Speed < 30 mph' if 'Speed < 30 mph' in reason_by_year.columns else None
    if speed_col:
        other_cols = [c for c in reason_by_year.columns if c != speed_col]
        reason_simple = pd.DataFrame({
            'Speed < 30 mph': reason_by_year[speed_col],
            'All Other Reasons': reason_by_year[other_cols].sum(axis=1)
        })
    else:
        reason_simple = pd.DataFrame({'All Other Reasons': reason_by_year.sum(axis=1)})

    fig, ax = plt.subplots(figsize=(10, 6))

    years = reason_simple.index
    bottom = np.zeros(len(years))
    stack_colors = [DENIAL_SHADES[0], '#BAB0AC']
    from matplotlib.patches import Patch
    legend_handles = []

    for col, color in zip(reason_simple.columns, stack_colors):
        vals = reason_simple[col].values
        ax.bar(years, vals, bottom=bottom, color=color, edgecolor='black', linewidth=0.5, zorder=3)
        legend_handles.append(Patch(facecolor=color, edgecolor='black', label=col))
        bottom += vals

    for i, yr in enumerate(years):
        total = int(bottom[i])
        ax.text(yr, total + 1, str(total), ha='center', va='bottom', fontsize=9, fontweight='bold')

    if speed_col:
        for i, yr in enumerate(years):
            speed_val = reason_simple.loc[yr, 'Speed < 30 mph']
            total = int(bottom[i])
            if total > 0:
                pct = speed_val / total * 100
                ax.text(yr, speed_val / 2, f'{pct:.0f}%', ha='center', va='center',
                        fontsize=8, fontweight='bold', color='white')

    ax.set_xlabel('Year', fontweight='bold')
    ax.set_ylabel('Number of Denials', fontweight='bold')
    ax.set_title(f'QCB5 Speed Bump Denial Reasons by Year\n(n={len(cb5_all_denied_recent):,}, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR})', fontweight='bold', fontsize=12)
    ax.legend(handles=legend_handles, loc='upper left', fontsize=9, framealpha=0.9)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_ylim(0, bottom.max() * 1.12)
    ax.xaxis.grid(False)

    fig.text(0.01, -0.02, 'Source: NYC Open Data — Speed Reducer Tracking System [9n6h-pt9g]',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_05c_denial_reasons_by_year.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    reason_simple.index.name = 'Year'
    reason_simple['Total'] = reason_simple.sum(axis=1)
    reason_simple['Source Dataset'] = 'Speed Reducer Tracking System [9n6h-pt9g]'
    reason_simple.to_csv(f'{OUTPUT_DIR}/table_05c_denial_reasons_by_year.csv')

    print("  Chart 05c saved.")


# ============================================================
# Chart 05z: Speed Bump Analysis Full History (combined — unchanged)
# ============================================================

def chart_05z_speed_bump_full(data):
    """Chart 5z: Speed Bump Analysis — full history (capped at last complete year)."""
    srts_resolved = data['srts_resolved']
    cb5_srts = data['cb5_srts']

    srts_capped = srts_resolved[srts_resolved['year'] <= LAST_COMPLETE_YEAR]
    cb5_capped = cb5_srts[cb5_srts['year'] <= LAST_COMPLETE_YEAR]

    queens_srts = srts_capped[srts_capped['borough'] == 'Queens'].copy()
    queens_srts['cb_num'] = pd.to_numeric(queens_srts['cb'], errors='coerce')

    cb_stats = queens_srts.groupby('cb_num').agg({
        'projectcode': 'count',
        'segmentstatusdescription': lambda x: (x == 'Not Feasible').sum()
    }).rename(columns={'projectcode': 'total', 'segmentstatusdescription': 'denied'})
    cb_stats.loc[405, 'total'] = len(cb5_capped)
    cb_stats.loc[405, 'denied'] = (cb5_capped['segmentstatusdescription'] == 'Not Feasible').sum()
    cb_stats['denial_rate'] = cb_stats['denied'] / cb_stats['total'] * 100
    cb_stats = cb_stats[cb_stats['total'] >= 50]
    cb_stats = cb_stats.sort_values('denial_rate', ascending=True)

    queens_denial_rate = (queens_srts['segmentstatusdescription'] == 'Not Feasible').sum() / len(queens_srts) * 100

    cb5_denied = cb5_capped[cb5_capped['segmentstatusdescription'] == 'Not Feasible'].copy()
    cb5_denied['reason_cat'] = cb5_denied['denialreason'].apply(_categorize_srts_denial)
    reason_counts = cb5_denied['reason_cat'].value_counts().sort_values(ascending=True)

    cb5_yearly = cb5_capped.groupby('year').agg({
        'projectcode': 'count',
        'segmentstatusdescription': lambda x: (x == 'Not Feasible').sum()
    }).rename(columns={'projectcode': 'total', 'segmentstatusdescription': 'denied'})
    cb5_yearly['denial_rate'] = cb5_yearly['denied'] / cb5_yearly['total'] * 100
    cb5_yearly = cb5_yearly[cb5_yearly['total'] >= 5]

    cw_yearly = srts_capped.groupby('year').agg({
        'projectcode': 'count',
        'segmentstatusdescription': lambda x: (x == 'Not Feasible').sum()
    }).rename(columns={'projectcode': 'total', 'segmentstatusdescription': 'denied'})
    cw_yearly['denial_rate'] = cw_yearly['denied'] / cw_yearly['total'] * 100
    cw_yearly = cw_yearly[cw_yearly['total'] >= 10]

    fig, axes = plt.subplots(1, 3, figsize=(14, 7))

    q_min_yr = int(queens_srts['year'].min())
    cb_labels = [f'CB{int(cb)-400}' for cb in cb_stats.index]
    colors = [COLORS['primary'] if cb != 405 else '#1B3F5E' for cb in cb_stats.index]
    bars1 = axes[0].barh(cb_labels, cb_stats['denial_rate'], color=colors, edgecolor='black', zorder=2)
    label_x = 101
    for bar, rate in zip(bars1, cb_stats['denial_rate']):
        axes[0].text(label_x, bar.get_y() + bar.get_height()/2, f'{rate:.0f}%', va='center', ha='left', fontsize=9)
    axes[0].axvline(x=queens_denial_rate, color=COLORS['denied'], linestyle='--', linewidth=1.5, zorder=4)
    axes[0].text(queens_denial_rate - 1, -0.8, f'Queens Avg {queens_denial_rate:.1f}%',
                 ha='right', fontsize=8, color=COLORS['denied'])
    axes[0].set_xlabel('Denial Rate (%)', fontweight='bold')
    axes[0].set_title(f'Speed Bump Denial Rates by Queens CB\n(n={len(queens_srts):,}, {q_min_yr}–{LAST_COMPLETE_YEAR})', fontweight='bold', fontsize=12)
    axes[0].set_xlim(0, 112)
    axes[0].yaxis.grid(False)

    cb5_min_yr = int(cb5_capped['year'].min())
    reason_colors = [COLORS['denied']] * len(reason_counts)
    bars2 = axes[1].barh(reason_counts.index, reason_counts.values, color=reason_colors, edgecolor='black', zorder=3)
    for bar, val in zip(bars2, reason_counts.values):
        pct = val / reason_counts.sum() * 100
        axes[1].text(val + 5, bar.get_y() + bar.get_height()/2, f'{pct:.0f}%', va='center', fontsize=9)
    axes[1].set_xlabel('Number of Denials', fontweight='bold')
    axes[1].set_title(f'QCB5 Speed Bump Denial Reasons\n(n={len(cb5_denied):,}, {cb5_min_yr}–{LAST_COMPLETE_YEAR})', fontweight='bold', fontsize=12)
    axes[1].set_xlim(0, reason_counts.max() * 1.18)
    axes[1].yaxis.grid(False)

    axes[2].plot(cb5_yearly.index, cb5_yearly['denial_rate'], marker='o', linewidth=2, markersize=4,
                 color=COLORS['primary'], label='QCB5', zorder=3)
    axes[2].plot(cw_yearly.index, cw_yearly['denial_rate'], marker='s', linewidth=2, markersize=3,
                 color=COLORS['citywide'], linestyle='--', label='Citywide', zorder=3)
    trend_min = int(min(cb5_yearly.index.min(), cw_yearly.index.min()))
    axes[2].set_xlabel('Year', fontweight='bold')
    axes[2].set_ylabel('Denial Rate (%)', fontweight='bold')
    axes[2].set_title(f'QCB5 Denial Rate Trends\n(n={int(cb5_yearly["total"].sum()):,}, {trend_min}–{LAST_COMPLETE_YEAR})', fontweight='bold', fontsize=12)
    axes[2].legend(loc='lower right', fontsize=9)
    all_rates = pd.concat([cb5_yearly['denial_rate'], cw_yearly['denial_rate']])
    axes[2].set_ylim(max(0, all_rates.min() - 5), min(108, all_rates.max() + 8))
    last_yr = cb5_yearly.index.max()
    last_rate = cb5_yearly.loc[last_yr, 'denial_rate']
    axes[2].annotate(f'{last_rate:.0f}%',
                     xy=(last_yr, last_rate),
                     xytext=(last_yr - 3, last_rate - 12),
                     fontsize=10, fontweight='bold', color=COLORS['denied'],
                     arrowprops=dict(arrowstyle='->', color=COLORS['denied'], lw=1.5), zorder=5)
    from matplotlib.ticker import MultipleLocator
    axes[2].xaxis.set_major_locator(MultipleLocator(5))
    axes[2].xaxis.set_minor_locator(MultipleLocator(1))

    fig.suptitle(f'Speed Bump (SRTS) Analysis, QCB5, {q_min_yr}–{LAST_COMPLETE_YEAR}', fontweight='bold', fontsize=14, y=1.02)
    fig.text(0.01, -0.02, 'Source: NYC Open Data — Speed Reducer Tracking System [9n6h-pt9g] | CB5 uses polygon filter; other Queens CBs use SRTS cb field',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_05z_speed_bump_full.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    table_05za = cb_stats.reset_index()
    table_05za.columns = ['Community Board', 'Total', 'Denied', 'Denial Rate (%)']
    table_05za['Geography Method'] = table_05za['Community Board'].apply(
        lambda x: 'CB5 polygon filter' if int(x) == 405 else 'SRTS cb field')
    table_05za['Community Board'] = table_05za['Community Board'].apply(lambda x: f'CB{int(x)-400}')
    table_05za['Denial Rate (%)'] = table_05za['Denial Rate (%)'].round(1)
    table_05za['Source Dataset'] = 'Speed Reducer Tracking System [9n6h-pt9g]'
    table_05za.to_csv(f'{OUTPUT_DIR}/table_05za_queens_cb_denial_rates_full.csv', index=False)

    table_05zb = reason_counts.reset_index()
    table_05zb.columns = ['Denial Reason', 'Count']
    table_05zb['Percent'] = (table_05zb['Count'] / table_05zb['Count'].sum() * 100).round(1)
    table_05zb['Source Dataset'] = 'Speed Reducer Tracking System [9n6h-pt9g]'
    table_05zb.to_csv(f'{OUTPUT_DIR}/table_05zb_denial_reasons_full.csv', index=False)

    table_05zc = cb5_yearly.reset_index()
    table_05zc.columns = ['Year', 'Total', 'Denied', 'Denial Rate (%)']
    table_05zc['Denial Rate (%)'] = table_05zc['Denial Rate (%)'].round(1)
    table_05zc['Source Dataset'] = 'Speed Reducer Tracking System [9n6h-pt9g]'
    table_05zc.to_csv(f'{OUTPUT_DIR}/table_05zc_cb5_trend_full.csv', index=False)

    print("  Chart 05z saved.")


# ============================================================
# Chart 06: Most Denied Intersections
# ============================================================

def _dedup_signal_studies(df):
    """De-duplicate signal study records that share the same externalreferencenumber."""
    ext = df['externalreferencenumber'].fillna('')
    is_dup_candidate = ext.str.startswith('DOT-')
    keep_as_is = df[~is_dup_candidate]
    dedup_pool = df[is_dup_candidate].copy()
    dedup_pool['statusdate'] = pd.to_datetime(dedup_pool['statusdate'], errors='coerce')
    deduped = dedup_pool.sort_values('statusdate', ascending=False).drop_duplicates(
        subset='externalreferencenumber', keep='first')
    return pd.concat([keep_as_is, deduped], ignore_index=True)


def chart_06_most_denied_intersections(data):
    """Chart 6: Most Denied Intersections."""
    cb5_no_aps = data['cb5_no_aps']

    cb5_no_aps_recent = cb5_no_aps[cb5_no_aps['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]
    cb5_denied = cb5_no_aps_recent[cb5_no_aps_recent['outcome'] == 'denied'].copy()

    cb5_denied = _dedup_signal_studies(cb5_denied)

    cb5_denied['location'] = cb5_denied.apply(
        lambda r: format_nyc_intersection(r['mainstreet'], r['crossstreet1'], sort_pair=True),
        axis=1,
    )

    location_counts = cb5_denied['location'].value_counts().head(10)

    fig, ax = plt.subplots(figsize=(10, 6))

    bars = ax.barh(location_counts.index[::-1], location_counts.values[::-1],
                   color=COLORS['denied'], edgecolor='black', zorder=3)

    for bar, val in zip(bars, location_counts.values[::-1]):
        ax.text(val + 0.1, bar.get_y() + bar.get_height()/2, str(val),
                va='center', ha='left', fontsize=10, fontweight='bold')

    ax.set_xlabel('Number of Explicit Denials', fontweight='bold')
    ax.set_title(f'Most frequently denied intersections in Queens CB 5\n(Explicit Signal Study Denials, Excl. APS, n={len(cb5_denied):,}, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR})',
                 fontweight='bold', fontsize=11.5)
    ax.set_xlim(0, location_counts.max() * 1.2)
    ax.yaxis.grid(False)

    fig.text(0.01, -0.02, 'Source: NYC Open Data: Signal Studies (w76s-c5u4) | De-duplicated by external reference number',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_06_most_denied_intersections.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    table_06 = location_counts.rename_axis('Intersection').reset_index(name='Denials')
    table_06['Source File'] = 'data_cb5_signal_studies.csv'
    table_06.to_csv(f'{OUTPUT_DIR}/table_06_most_denied_intersections.csv', index=False)

    print("  Chart 06 saved.")


# ============================================================
# Chart 07: Most Denied Streets for Speed Bumps
# ============================================================

def chart_07_most_denied_streets_speed_bumps(data):
    """Chart 7: Most Denied Streets for Speed Bumps (study window)."""
    cb5_srts = data['cb5_srts'].copy()

    cb5_srts_recent = cb5_srts[cb5_srts['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]

    cb5_srts_denied = cb5_srts_recent[cb5_srts_recent['segmentstatusdescription'] == 'Not Feasible'].copy()
    n_denied = len(cb5_srts_denied)

    cb5_srts_denied['street_clean'] = cb5_srts_denied['onstreet'].apply(format_nyc_street)
    street_counts = cb5_srts_denied['street_clean'].value_counts().head(10)

    fig, ax = plt.subplots(figsize=(10, 6))

    bars = ax.barh(street_counts.index[::-1], street_counts.values[::-1],
                   color=COLORS['denied'], edgecolor='black', zorder=3)

    max_val = street_counts.max()
    for bar, val in zip(bars, street_counts.values[::-1]):
        ax.text(val + max_val * 0.01, bar.get_y() + bar.get_height()/2, str(val),
                va='center', ha='left', fontsize=10, fontweight='bold')

    ax.set_xlabel('Number of Denials', fontweight='bold')
    ax.set_title(f'Most Denied Streets for Speed Bumps in QCB5, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR} (n={n_denied:,} denials)',
                 fontweight='bold', fontsize=12)
    ax.set_xlim(0, max_val * 1.15)
    ax.yaxis.grid(False)

    fig.text(0.01, -0.02, 'Source: NYC Open Data — Speed Reducer Tracking System [9n6h-pt9g] | Each entry counts individual street segments denied',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_07_most_denied_streets_speed_bumps.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    table_07 = street_counts.rename_axis('Street').reset_index(name='Denials')
    table_07['Source File'] = 'srts_citywide.csv'
    table_07.to_csv(f'{OUTPUT_DIR}/table_07_most_denied_streets_speed_bumps.csv', index=False)

    print("  Chart 07 saved.")


# ============================================================
# Street Name Normalizer
# ============================================================

def _normalize_street_name(name):
    """Normalize street names using canonical NYC DCP LION-aligned Title Case."""
    return format_nyc_street(name)


# ============================================================
# Chart 08a: Top 10 Streets by Crash Count
# ============================================================

def chart_08a_crash_count(data):
    """Chart 08a: Top 10 Streets by Crash Count."""
    cb5_crashes = data['cb5_crashes'].copy()

    cb5_crashes['year'] = cb5_crashes['crash_date'].dt.year
    cb5_crashes = cb5_crashes[cb5_crashes['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]

    cb5_crashes['street_clean'] = cb5_crashes['on_street_name'].apply(_normalize_street_name)

    street_crashes = cb5_crashes[cb5_crashes['street_clean'] != ''].groupby('street_clean').agg({
        'collision_id': 'count',
        'number_of_persons_injured': 'sum',
        'number_of_pedestrians_injured': 'sum',
        'number_of_cyclist_injured': 'sum',
        'number_of_motorist_injured': 'sum'
    }).rename(columns={
        'collision_id': 'crashes',
        'number_of_persons_injured': 'injuries',
        'number_of_pedestrians_injured': 'ped_injuries',
        'number_of_cyclist_injured': 'cyclist_injuries',
        'number_of_motorist_injured': 'motorist_injuries'
    })

    street_crashes_by_crash = street_crashes.sort_values('crashes', ascending=False).head(10)
    n_crashes = len(cb5_crashes)

    fig, ax = plt.subplots(figsize=(10, 6))

    bars = ax.barh(street_crashes_by_crash.index[::-1], street_crashes_by_crash['crashes'].values[::-1],
                   color=COLORS['crash'], edgecolor='black', zorder=3)
    for bar, val in zip(bars, street_crashes_by_crash['crashes'].values[::-1]):
        ax.text(val + 1, bar.get_y() + bar.get_height()/2, str(int(val)),
                va='center', ha='left', fontsize=9, fontweight='bold')

    ax.set_xlabel('Number of Crashes', fontweight='bold')
    ax.set_title(f'QCB5 Top 10 Streets by Crash Count\n(n={n_crashes:,} crashes, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR})',
                 fontweight='bold', fontsize=12)
    ax.yaxis.grid(False)

    fig.text(0.01, -0.02,
             'Source: NYC Open Data — Motor Vehicle Collisions [h9gi-nx95] | CB5 defined by community district polygon',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_08a_crash_count.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    table_08_crashes = street_crashes_by_crash[['crashes', 'injuries', 'ped_injuries']].reset_index()
    table_08_crashes.columns = ['Street', 'Crashes', 'Injuries', 'Pedestrian Injuries']
    table_08_crashes['Source Dataset'] = 'Motor Vehicle Collisions [h9gi-nx95]'
    table_08_crashes.to_csv(f'{OUTPUT_DIR}/table_08a_crash_hotspots_by_crashes.csv', index=False)

    print("  Chart 08a saved.")

    return street_crashes


# ============================================================
# Chart 08b: Top 10 Streets by Persons Injured
# ============================================================

def chart_08b_crash_injuries(data, street_crashes=None):
    """Chart 08b: Top 10 Streets by Persons Injured (stacked by type)."""
    if street_crashes is None:
        cb5_crashes = data['cb5_crashes'].copy()
        cb5_crashes['year'] = cb5_crashes['crash_date'].dt.year
        cb5_crashes = cb5_crashes[cb5_crashes['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]
        cb5_crashes['street_clean'] = cb5_crashes['on_street_name'].apply(_normalize_street_name)
        street_crashes = cb5_crashes[cb5_crashes['street_clean'] != ''].groupby('street_clean').agg({
            'collision_id': 'count',
            'number_of_persons_injured': 'sum',
            'number_of_pedestrians_injured': 'sum',
            'number_of_cyclist_injured': 'sum',
            'number_of_motorist_injured': 'sum'
        }).rename(columns={
            'collision_id': 'crashes',
            'number_of_persons_injured': 'injuries',
            'number_of_pedestrians_injured': 'ped_injuries',
            'number_of_cyclist_injured': 'cyclist_injuries',
            'number_of_motorist_injured': 'motorist_injuries'
        })
        n_crashes = len(cb5_crashes)
    else:
        n_crashes = data['cb5_crashes']['crash_date'].dt.year.between(STUDY_START_YEAR, LAST_COMPLETE_YEAR).sum()

    street_crashes_by_injury = street_crashes.sort_values('injuries', ascending=False).head(10)

    fig, ax = plt.subplots(figsize=(10, 6))

    top10_inj = street_crashes_by_injury.iloc[::-1]
    y_labels = top10_inj.index

    from matplotlib.patches import Patch

    ped_vals = top10_inj['ped_injuries'].values.astype(int)
    cyc_vals = top10_inj['cyclist_injuries'].values.astype(int)
    mot_vals = top10_inj['motorist_injuries'].values.astype(int)

    ax.barh(y_labels, ped_vals, color=COLORS['denied'],
            edgecolor='black', linewidth=0.5, zorder=3, label='Pedestrians')
    ax.barh(y_labels, cyc_vals, left=ped_vals, color=COLORS['citywide'],
            edgecolor='black', linewidth=0.5, zorder=3, label='Cyclists')
    ax.barh(y_labels, mot_vals, left=ped_vals + cyc_vals, color=COLORS['crash_alt'],
            edgecolor='black', linewidth=0.5, zorder=3, label='Motorists')

    for i, (p, c, m) in enumerate(zip(ped_vals, cyc_vals, mot_vals)):
        total = p + c + m
        ax.text(total + 1, i, str(total),
                va='center', ha='left', fontsize=9, fontweight='bold')

    ax.set_xlabel('Number of Persons Injured', fontweight='bold')
    ax.set_title(f'QCB5 Top 10 Streets by Persons Injured\n(n={n_crashes:,} crashes, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR})',
                 fontweight='bold', fontsize=12)
    ax.yaxis.grid(False)
    ax.legend(loc='lower right', fontsize=9, framealpha=0.9)

    fig.text(0.01, -0.02,
             'Source: NYC Open Data — Motor Vehicle Collisions [h9gi-nx95] | CB5 defined by community district polygon',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_08b_crash_injuries.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    table_08_injuries = street_crashes_by_injury[['crashes', 'injuries', 'ped_injuries']].reset_index()
    table_08_injuries.columns = ['Street', 'Crashes', 'Injuries', 'Pedestrian Injuries']
    table_08_injuries['Source Dataset'] = 'Motor Vehicle Collisions [h9gi-nx95]'
    table_08_injuries.to_csv(f'{OUTPUT_DIR}/table_08b_crash_hotspots_by_injuries.csv', index=False)

    print("  Chart 08b saved.")


# ============================================================
# Chart 12: Request Type Distribution
# ============================================================

def chart_12_request_types(data):
    """Chart 12: Request type mix for CB5 and citywide records."""
    cb5_no_aps = data['cb5_no_aps']
    signal_no_aps = data['signal_no_aps']
    srts_resolved = data['srts_resolved']
    cb5_srts = data['cb5_srts']

    cb5_recent = cb5_no_aps[cb5_no_aps['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]
    cw_recent = signal_no_aps[signal_no_aps['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]
    srts_recent = srts_resolved[srts_resolved['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]
    cb5_srts_recent = cb5_srts[cb5_srts['year'].between(STUDY_START_YEAR, LAST_COMPLETE_YEAR)]

    cb5_by_type = cb5_recent.groupby('requesttype').size().sort_values(ascending=False)
    cw_by_type = cw_recent.groupby('requesttype').size().sort_values(ascending=False)

    request_types = ['Traffic Signal', 'All-Way Stop', 'Leading Pedestrian Interval',
                     'Left Turn Arrow/Signal', 'Speed Bumps']
    cb5_counts = []
    cw_counts = []

    for rtype in request_types:
        if rtype == 'Speed Bumps':
            cb5_counts.append(len(cb5_srts_recent))
            cw_counts.append(len(srts_recent))
        else:
            cb5_counts.append(cb5_by_type.get(rtype, 0))
            cw_counts.append(cw_by_type.get(rtype, 0))

    cb5_total = sum(cb5_counts)
    cw_total = sum(cw_counts)
    cb5_pct = [c / cb5_total * 100 for c in cb5_counts]
    cw_pct = [c / cw_total * 100 for c in cw_counts]

    fig, ax = plt.subplots(figsize=(10, 6))

    x = np.arange(len(request_types))
    width = 0.35

    bars1 = ax.bar(x - width/2, cb5_pct, width, label=f'QCB5 (n={cb5_total:,})',
                   color=COLORS['primary'], edgecolor='black', zorder=3)
    bars2 = ax.bar(x + width/2, cw_pct, width, label=f'Citywide (n={cw_total:,})',
                   color=COLORS['citywide'], edgecolor='black', zorder=3)

    for bar, pct in zip(bars1, cb5_pct):
        if pct > 1:
            ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5, f'{pct:.1f}%',
                    ha='center', va='bottom', fontsize=10, fontweight='bold')
    for bar, pct in zip(bars2, cw_pct):
        if pct > 1:
            ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5, f'{pct:.1f}%',
                    ha='center', va='bottom', fontsize=10, fontweight='bold')

    ax.set_ylabel('Share of Total Requests (%)', fontweight='bold')
    ax.set_title(f'QCB5 and Citywide Request Type Mix\n(Excl. APS, n={cb5_total:,}, {STUDY_START_YEAR}–{LAST_COMPLETE_YEAR})',
                 fontweight='bold', fontsize=12)
    ax.set_xticks(x)
    ax.set_xticklabels([t.replace('/', '/\n') for t in request_types], fontsize=10)
    ax.legend(loc='upper left', fontsize=10)
    ax.set_ylim(0, max(max(cb5_pct), max(cw_pct)) * 1.15)
    ax.xaxis.grid(False)

    fig.text(0.01, -0.02, 'Source: NYC Open Data — Signal Studies [w76s-c5u4], Speed Reducer Tracking System [9n6h-pt9g] | APS excluded',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_12_request_types_distribution.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    table_12 = pd.DataFrame({
        'Request Type': request_types,
        'CB5 Count': cb5_counts,
        'CB5 Share (%)': [round(p, 1) for p in cb5_pct],
        'Citywide Count': cw_counts,
        'Citywide Share (%)': [round(p, 1) for p in cw_pct]
    })
    table_12['Source Dataset'] = table_12['Request Type'].apply(
        lambda t: 'Speed Reducer Tracking System [9n6h-pt9g]' if t == 'Speed Bumps'
        else 'Signal Studies [w76s-c5u4]')
    table_12.to_csv(f'{OUTPUT_DIR}/table_12_request_type_mix.csv', index=False)

    print("  Chart 12 saved.")


# ============================================================
# Chart 14: QCB5 APS Installations by Year
# ============================================================

def chart_14_aps_installed(data):
    """Chart 14: QCB5 Accessible Pedestrian Signal Installations by Year."""
    print("  Generating Chart 14: APS Installations by Year...")

    aps_path = f'{DATA_DIR}/aps_installed_citywide.csv'
    if not os.path.exists(aps_path):
        print("  WARNING: APS installed data not found, skipping chart 14.")
        return

    aps = pd.read_csv(aps_path, low_memory=False)

    # Filter to QCB5: borocd='405' (borough 4=Queens, district 05)
    aps['borocd_num'] = pd.to_numeric(aps['borocd'], errors='coerce')
    cb5_aps = aps[aps['borocd_num'] == 405].copy()

    # Parse installation date
    cb5_aps['install_date'] = pd.to_datetime(cb5_aps['date_insta'], errors='coerce')
    cb5_aps = cb5_aps[cb5_aps['install_date'].notna()].copy()
    cb5_aps['year'] = cb5_aps['install_date'].dt.year

    # Cap at last complete year
    cb5_aps = cb5_aps[cb5_aps['year'] <= LAST_COMPLETE_YEAR]

    n_total = len(cb5_aps)
    if n_total == 0:
        print("  WARNING: No CB5 APS installations found, skipping chart 14.")
        return

    min_yr = int(cb5_aps['year'].min())
    max_yr = min(int(cb5_aps['year'].max()), LAST_COMPLETE_YEAR)

    yearly = cb5_aps.groupby('year').size().reindex(range(min_yr, max_yr + 1), fill_value=0)
    cumulative = yearly.cumsum()

    fig, ax1 = plt.subplots(figsize=(10, 6))

    # Bars: installations per year
    bars = ax1.bar(yearly.index, yearly.values, color=COLORS['aps'],
                   edgecolor='black', zorder=3, alpha=0.85)
    for bar, val in zip(bars, yearly.values):
        if val > 0:
            ax1.text(bar.get_x() + bar.get_width()/2, val + 0.3,
                     str(val), ha='center', va='bottom', fontsize=9, fontweight='bold')

    ax1.set_xlabel('Year', fontweight='bold')
    ax1.set_ylabel('Installations per Year', fontweight='bold', color=COLORS['aps'])
    ax1.tick_params(axis='y', labelcolor=COLORS['aps'])
    ax1.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax1.xaxis.grid(False)

    # Line: cumulative total (right y-axis)
    ax2 = ax1.twinx()
    ax2.plot(cumulative.index, cumulative.values, marker='o', markersize=5,
             linewidth=2, color=COLORS['primary'], zorder=4)
    ax2.set_ylabel('Cumulative Total', fontweight='bold', color=COLORS['primary'])
    ax2.tick_params(axis='y', labelcolor=COLORS['primary'])

    ax1.set_title(f'Queens CB 5 accessible pedestrian signal installations by year\n(n={n_total:,}, {min_yr}–{max_yr})',
                  fontweight='bold', fontsize=12)

    fig.text(0.01, -0.02,
             'Source: NYC Open Data: APS Installed (de3m-c5p4) | Excluded from discretionary denial-rate calculations',
             ha='left', fontsize=9, style='italic', color='#333333')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/chart_14_aps_installed_by_year.png', dpi=300,
                bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()

    # Save CSV
    table_14 = pd.DataFrame({
        'Year': yearly.index,
        'Installations': yearly.values,
        'Cumulative': cumulative.values,
    })
    table_14['Source Dataset'] = 'APS Installed [de3m-c5p4]'
    table_14.to_csv(f'{OUTPUT_DIR}/table_14_aps_installed_by_year.csv', index=False)

    print("  Chart 14 saved.")


# ============================================================
# Main
# ============================================================

def main():
    """Generate all charts."""
    print("=" * 60)
    print("CB5 SAFETY ANALYSIS - CHART GENERATION")
    print("=" * 60)

    # Load and prepare data
    signal_studies, srts, crashes, cb5_studies = load_data()
    data = prepare_data(signal_studies, srts, crashes, cb5_studies)

    print("\nGenerating charts...")

    # Individual charts (study window)
    chart_01_request_volume_by_borough(data)
    chart_01a_request_volume_by_type(data)
    chart_01b_requests_by_year(data)
    chart_01c_cb5_requests_by_type(data)
    sig_d, sig_a, sig_c, sig_rate = chart_01d_signal_outcomes(data)
    srts_d, srts_a, srts_rate = chart_01e_srts_outcomes(data)
    save_table_01d(sig_d, sig_a, sig_c, sig_rate, srts_d, srts_a, srts_rate)
    chart_02_denial_rates_by_borough(data)
    chart_03a_signal_volume(data)
    chart_03b_signal_denial_rates(data)
    chart_03c_srts_volume(data)
    chart_03d_srts_denial_rates(data)
    chart_04_denial_rates_by_type(data)
    chart_05a_queens_cb_denial_rates(data)
    chart_05b_denial_reasons(data)
    chart_05c_denial_reasons_by_year(data)
    chart_06_most_denied_intersections(data)
    chart_07_most_denied_streets_speed_bumps(data)
    street_crashes = chart_08a_crash_count(data)
    chart_08b_crash_injuries(data, street_crashes)
    chart_12_request_types(data)
    chart_14_aps_installed(data)

    # Generate z-series (full history)
    print("\nGenerating z-series (full history)...")
    chart_01z_request_volume_full(data)
    chart_01bz_requests_by_year_full(data)
    chart_03z_year_over_year_full(data)
    chart_05z_speed_bump_full(data)

    print("\nAll charts saved to output/")
    print("=" * 60)


if __name__ == "__main__":
    main()
