# NYC DOT safety data dictionary

This document describes all datasets used in the Queens CB 5 safety infrastructure analysis.

---

## Quick reference: dataset URLs

| Dataset | NYC Open Data URL | Endpoint ID |
|---------|-------------------|-------------|
| Traffic Signal Studies | https://data.cityofnewyork.us/Transportation/Traffic-Signal-and-All-Way-Stop-Study-Requests/w76s-c5u4 | `w76s-c5u4` |
| Speed Reducer (SRTS) | https://data.cityofnewyork.us/Transportation/Speed-Reducer-Tracking-System-SRTS-/9n6h-pt9g | `9n6h-pt9g` |
| APS Installed | https://data.cityofnewyork.us/Transportation/Accessible-Pedestrian-Signal-Locations/de3m-c5p4 | `de3m-c5p4` |
| Motor Vehicle Crashes | https://data.cityofnewyork.us/Public-Safety/Motor-Vehicle-Collisions-Crashes/h9gi-nx95 | `h9gi-nx95` |
| 311 Service Requests | https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2020-to-Present/erm2-nwe9 | `erm2-nwe9` |

---

## 1. Traffic signal and all-way stop study requests

**Purpose:** Primary dataset tracking formal infrastructure requests to NYC DOT for traffic signals, all-way stops, APS, LPIs, and left-turn controls.

**File:** `data_raw/signal_studies_citywide.csv`  
**Records in current committed raw snapshot:** 76,748 citywide  
**Time range in current committed raw snapshot:** 1996 to 2026

### Key fields

| Field | Description | Example values |
|-------|-------------|----------------|
| `referencenumber` | Request identifier; not guaranteed unique in the committed raw snapshot because duplicate source rows exist | CQ25-3181, CM22-1234 |
| `daterequested` | Date request was submitted | 2025-10-06T00:00:00.000 |
| `statusdescription` | Current DOT outcome status | See status taxonomy below |
| `studystatus` | Open/Closed indicator | OPEN, CLOSED |
| `requesttype` | Type of infrastructure requested | Traffic Signal, All-Way Stop, APS |
| `borough` | Borough | Queens, Brooklyn, etc. |
| `mainstreet` | Primary street of intersection | METROPOLITAN AVENUE |
| `crossstreet1` | Cross street | 69 STREET |
| `crossstreet2` | Second cross street (if applicable) | |
| `schoolcrossing` | Near a school? | Yes, No |
| `schoolname` | Name of nearby school | P.S. 229 EMANUEL KAPLAN |
| `visionzero` | Vision Zero priority location? | Yes, No |

### Status descriptions (`statusdescription`)

**Explicitly denied statuses:**

| Status | Meaning |
|--------|---------|
| `Study Request Denial` | Explicit DOT denial |
| `Denial - Sent to Enhanced Intersection` | Denied and referred for other treatment |

**Explicitly approved statuses:**

| Status | Meaning |
|--------|---------|
| `Signal Approval` | Traffic signal installation approved |
| `Conditional Signal Appoval` | Conditional traffic signal approval (DOT spelling variant) |
| `A/W Approval` | All-Way Stop approved |
| `L/T Approval` | Left Turn signal approved |
| `LPI Approval` | Leading Pedestrian Interval approved |
| `APS Ranking Completed; Awaiting Design` | APS approved, in installation queue |
| `APS Installed` | APS physically installed |

**Completed without public decision label (`completed_no_decision`):**

| Status | Meaning |
|--------|---------|
| `Engineering Study Completed (Signals Engineering)` | Study closed by Signals Engineering without an approval or denial label in `statusdescription`. LPI and Left Turn studies close almost exclusively under this status from 2020 onward; citywide `findings` text confirms it includes both approvals and denials. Reported separately from explicit denial rates. |

**Pending statuses:**

| Status | Meaning |
|--------|---------|
| `Case Forward to Another Unit` | Referred internally without final outcome |
| `Construction In-Progress; Study On-Hold` | Waiting for construction to finish |
| `Consultant Study In Progress / Under Review` | Still under review |

### Request types (`requesttype`, full raw snapshot 1996 to 2026)

Explicit denial rate equals `explicitly denied / (explicitly denied + explicitly approved)`, excluding unlabeled `Engineering Study Completed` closures.

| Type | Description | Citywide count | Explicit denial rate | Completed (no public label) |
|------|-------------|----------------|----------------------|-----------------------------|
| Traffic Signal | New traffic light | 29,736 | 77.7% | 9,946 |
| All-Way Stop | All-way stop sign at intersection | 22,270 | 86.2% | 2 |
| Accessible Pedestrian Signal | APS for blind and low-vision pedestrians | 5,163 | 0.5%* | 841 |
| Left Turn Arrow/Signal | Dedicated left-turn signal | 5,347 | 85.6% | 2,011 |
| Leading Pedestrian Interval | Head start for pedestrians | 2,496 | 74.1% | 1,334 |

*APS is tracked separately because installed APS inventory is not comparable to discretionary request outcomes in this analysis.

---

## 2. Speed Reducer Tracking System (SRTS)

**Purpose:** Tracks requests for speed bumps and speed cushions.

**File:** `data_raw/srts_citywide.csv`  
**Records in current committed raw snapshot:** 60,937 citywide  
**Time range in current committed raw snapshot:** 1990 to 2026

### Key fields

| Field | Description | Example values |
|-------|-------------|----------------|
| `projectcode` | Unique project ID | SR-20240212-31334 |
| `cb` | Community Board code | 405 (Queens CB 5) |
| `borough` | Borough | Queens |
| `segmentstatusdescription` | Engineering feasibility outcome | Not Feasible, Feasible |
| `denialreason` | Recorded reason for denial | See denial reasons below |
| `onstreet` | Street where speed reducer was requested | 87 AVENUE |
| `fromstreet` / `tostreet` | Block boundaries | 144 STREET to 148 STREET |
| `speedcushion` | Whether segment uses bus-friendly speed cushions | Yes, No |
| `requestdate` | Date of original request | 2024-02-12 |
| `closeddate` | Date request was resolved | 2024-06-20 |

### Community board codes

Format: `[Borough Code][District Number]` (1 Manhattan, 2 Bronx, 3 Brooklyn, 4 Queens, 5 Staten Island). **Queens CB 5 = 405.**

### Denial reasons (Queens CB 5, 2020 to 2025)

| Reason | Count | Notes |
|--------|-------|-------|
| Speed < 30 mph | 364 | Measured 85th-percentile radar travel speed below 30 mph |
| Other | 19 | Does not match a standard category |
| Not Specified | 17 | No denial reason recorded |
| Near Speed Camera | 16 | Near an automated enforcement location |
| Street Too Short | 11 | Insufficient block length |
| Driveways | 3 | Physical constraints from driveways or curb cuts |

---

## 3. Accessible Pedestrian Signal (APS) locations

**Purpose:** Tracks installed APS devices rather than pending requests.

**File:** `data_raw/aps_installed_citywide.csv`  
**Records in current committed raw snapshot**: 4,404 installed citywide

APS devices provide audible and vibrotactile cues at crosswalks. Primary references: [remedial order PDF](https://dralegal.org/wp-content/uploads/2018/06/208_Remedial_Order_ACC.pdf) and [NYC DOT APS program](https://www.nyc.gov/html/dot/html/infrastructure/accessiblepedsignals.shtml). This analysis displays installed APS inventory (`de3m-c5p4`) as a separate map and count layer and excludes APS from discretionary denial-rate calculations.

### APS by borough (installed)

| Borough | Installed |
|---------|-----------|
| Brooklyn | 1,127 |
| Queens | 1,050 |
| Bronx | 855 |
| Manhattan | 776 |
| Staten Island | 596 |
| **Queens CB 5 (`borocd=405`)** | **102** |

---

## 4. Motor Vehicle Collisions (crashes)

**Purpose:** NYPD motor vehicle collision records used for 150-meter crash proximity analysis around safety requests.

**File:** `data_raw/crashes_queens_2020plus.csv`  
**Records:** 9,967 bounding-box injury and fatal crash candidates (2020 onward); downstream scripts filter strictly to the Queens CB 5 polygon, yielding 4,274 crashes in 2020 through 2025.

---

## 5. NYC 311 Service Requests (DOT)

**File:** `data_raw/311_cb5_dot_2020plus.csv` (optional gitignored live-fetch output; not consumed by chart or map pipelines because 311 primarily tracks maintenance complaints rather than new infrastructure engineering studies).

---

## Queens CB 5 key statistics summary

Generated tables in `output/` are the authoritative statistics for the 2020 through 2025 snapshot. In `output/table_01d_denied_vs_approved.csv`, Queens CB 5 records 233 explicitly denied, 40 explicitly approved, and 179 completed (no public decision label) non-APS signal studies (85.3 percent explicit denial rate), alongside 430 denied and 6 approved speed-bump requests (98.6 percent denial rate). Across all historical SRTS years, 2,142 resolved in-polygon Queens CB 5 records remain after filtering 28 out-of-polygon rows from 2,170 raw `cb=405` records.
