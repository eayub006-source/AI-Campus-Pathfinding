# AI Campus Pathfinding

![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

An interactive campus pathfinding and dynamic route optimization application
that demonstrates intelligent route planning through graph-search algorithms
and changing environmental conditions.

Pick a start and destination, choose an algorithm, and the app computes a
route across a modelled campus walkway network — then lets you block paths,
simulate congestion, and watch the route adapt. Every search is recorded,
browsable, exportable, and aggregated into an analytics dashboard.

## Table of Contents

- [1. Project Title and Overview](#1-project-title-and-overview)
- [2. Key Features](#2-key-features)
- [3. Application Screenshots](#3-application-screenshots)
- [4. How It Works](#4-how-it-works)
- [5. Pathfinding Algorithms](#5-pathfinding-algorithms)
  - [Breadth-First Search (BFS)](#breadth-first-search-bfs)
  - [Dijkstra's Algorithm](#dijkstras-algorithm)
  - [A* Search](#a-search)
- [6. Dynamic Environment Simulation](#6-dynamic-environment-simulation)
- [7. Route History and Analytics](#7-route-history-and-analytics)
- [8. System Architecture](#8-system-architecture)
- [9. Technology Stack](#9-technology-stack)
- [10. Database and Persistence](#10-database-and-persistence)
- [11. Project Structure](#11-project-structure)
- [12. Installation and Local Setup](#12-installation-and-local-setup)
- [13. Environment Variables and Secrets Configuration](#13-environment-variables-and-secrets-configuration)
- [14. Running the Application](#14-running-the-application)
- [15. Running Tests](#15-running-tests)
- [16. Code Quality and CI/CD](#16-code-quality-and-cicd)
- [17. Deployment Instructions](#17-deployment-instructions)
- [18. Data Accuracy, Assumptions and Limitations](#18-data-accuracy-assumptions-and-limitations)
- [19. Security Considerations](#19-security-considerations)
- [20. Troubleshooting](#20-troubleshooting)
- [21. Future Improvements](#21-future-improvements)
- [22. License and Acknowledgements](#22-license-and-acknowledgements)

---

## 1. Project Title and Overview

**AI Campus Pathfinding** is a Streamlit application built around a single
idea: campus navigation is a graph problem, and different graph-search
algorithms answer it differently. The app models a university campus as a
graph of walkable locations connected by paths with metre-based costs, then
routes between any two locations with BFS, Dijkstra, or A* search.

On top of routing it layers three things that make the behaviour observable:

- a **dynamic environment simulator** — block a walkway or inflate its cost
  to simulate congestion, and routes replan around the change;
- a **persistent route history** — every calculation (successful or not) is
  recorded, with honest reporting of whether the record was actually saved;
- an **analytics dashboard and algorithm lab** — aggregate history into KPIs
  and charts, and benchmark the algorithms against each other, including how
  their visualizations expand the search frontier.

The interface has eight pages, reached from the sidebar radio navigation:
**Overview**, **Campus Map**, **Route Planner**, **Route History**,
**Analytics Dashboard**, **Environment Simulator**, **Algorithm Lab**, and
**About & Documentation**. The sidebar also shows live environment status,
network counts (walkable locations / landmarks / routable connections), and
which history storage backend is active.

## 2. Key Features

| Feature | What it does |
|---|---|
| Route Planner | Start/destination pickers (walkable locations only), algorithm choice, swap button, animated/feature-rich map result, step-by-step directions with `.txt` download |
| Three algorithms | BFS (fewest edges), Dijkstra (minimum cost), A* with selectable heuristic (Euclidean / Manhattan / zero) and scale |
| Environment Simulator | Block/unblock individual connections, apply congestion cost multipliers, reset — changes apply to subsequent routing and trigger replanning |
| Stale-result protection | Changing selections or the environment automatically replans instead of showing a route that no longer matches the inputs |
| Route History | Filterable, searchable, database-paginated table of every recorded search; per-record detail view; CSV/JSON export; guarded clear-history |
| Honest persistence | The planner reports `Saved`, `Not saved`, or `Not recorded` for each search; a failed history write never hides or breaks the route |
| Analytics Dashboard | Six KPIs and seven charts computed live from stored history |
| Algorithm Lab | Per-algorithm explanations, side-by-side comparison with optimality-guarantee labels, and step-through search visualization |
| Pluggable storage | PostgreSQL (Neon), SQLite, or in-memory — selected automatically by configuration, with graceful fallback |
| Campus Map page | Full-network Plotly map (compact or detailed labels) with an approximate-layout notice |

## 3. Application Screenshots

No screenshots are committed to this repository yet, so this section does not
embed images. The table below is a page-by-page guide to what each screen
shows; take screenshots locally (`streamlit run app.py`, Section 14) if you
need them for a report or presentation.

| Page | Contents |
|---|---|
| Overview | Campus network map, current session result, recent route searches, available algorithms |
| Campus Map | Full walkable network with labelled locations and open/blocked/congested connection styling |
| Route Planner | Endpoint and algorithm controls, route map, result metrics (cost, edges, explored nodes, time, history status), directions |
| Route History | Filter/search controls, paginated records table, record detail, export buttons, clear-history |
| Analytics Dashboard | KPI cards plus usage/activity/location/cost/time charts |
| Environment Simulator | Connection picker with status and base cost, block/unblock/congest/reset actions |
| Algorithm Lab | BFS, Dijkstra, and A* tabs; Comparison tab; Visualize tab with step-through playback |
| About & Documentation | In-app project and algorithm documentation |

## 4. How It Works

### The campus graph

The campus is data, not code: `data/campus_map.json` defines the graph, and
the app loads it with `CampusMap.from_json` (`core/campus_map.py`).

- **Locations (nodes)** — 29 modelled places. 28 are *walkable* and routable;
  one, `campus_lake`, is a non-walkable landmark/obstacle. Landmarks are drawn
  on the map but are never offered as endpoints, and edges incident to them
  are excluded from routing, so no route can pass through the lake.
- **Connections (edges)** — 43 undirected paths between locations (39 open
  walkable edges in the shipped data, none blocked initially). Each edge has a
  `base_cost` and a `current_cost`, both in metres; routing always uses
  `current_cost`. `status` is `"open"` or `"blocked"`.
- **Edge costs** — every edge cost is at least the straight-line distance
  between its endpoints. This property is what keeps the Euclidean A*
  heuristic admissible (Section 5) and is enforced when the dataset is
  generated (`tools/build_campus_map.py`).
- **Adjacency** — `CampusMap.neighbors(id)` returns only open edges to
  walkable neighbours, with their current costs, sorted for deterministic
  behaviour. All three algorithms search this same adjacency view, which is
  how blocking and congestion take effect without any algorithm changes.

### A route calculation, end to end

1. The user picks start, destination, and algorithm in the Route Planner.
   The default algorithm is Dijkstra (`config.DEFAULT_ALGORITHM`).
2. `services/route_service.py` validates the request and runs the selected
   finder (`algorithms/bfs.py`, `dijkstra.py`, or `astar.py`). All finders
   return the same `RouteResult`: found flag, path, total cost, edge count,
   explored-node count, execution time, and message.
3. Invalid endpoints (unknown id, or a landmark) raise `CampusMapError`;
   an unreachable destination returns `found=False` with an empty path —
   by design, never an exception shown to the user.
4. The result is rendered on the Plotly campus map (`visualization/map_view.py`)
   with planned-route styling, plus metrics and step-by-step directions
   (`analysis/route_directions.py`) with a `.txt` download.
5. A history record is written (Section 7/10) and its outcome is reported to
   the user. If the write fails, the route is still displayed.

### Environment changes and replanning

Environment edits are **not** applied by mutating a long-lived graph object.
Blocked pairs and cost overrides are stored as plain session data
(`env_blocked`, `env_costs`, plus a generation counter), and the campus graph
is rebuilt from the data file plus those records on every run
(`app.py`). This keeps the UI, algorithms, and map visualisation in sync by
construction.

Because of that design, stale results are a real risk, and the app guards
against them: changing start, destination, or algorithm (including Swap), or
returning to the planner after a simulator change, detects the mismatch
(`result_needs_replan()` / `path_is_valid()` in `services/route_service.py`,
aided by an environment-generation stamp) and replans automatically. The
simulator can also recalculate after each change if auto-recalculate is on.

## 5. Pathfinding Algorithms

All three algorithms operate on the same graph and return the same result
structure. They differ in what they optimize and in their guarantees —
verified exhaustively over all 756 ordered location pairs (Section 5.4).

| Algorithm | Optimizes | Edge weights | Optimality guarantee |
|---|---|---|---|
| BFS | Fewest edges (hops) | Ignored (unweighted) | Fewest edges; **not** minimum weighted cost |
| Dijkstra | Minimum total cost | Non-negative required | Always optimal |
| A* (Euclidean, scale 1.0) | Minimum total cost | Non-negative required | Always optimal on this dataset (admissible + consistent heuristic) |
| A* (zero heuristic) | Minimum total cost | Non-negative required | Always optimal (degenerates to Dijkstra) |
| A* (Manhattan / scaled ×1.5) | Minimum total cost | Non-negative required | **Not guaranteed** — may return a suboptimal route (still valid) |

### Breadth-First Search (BFS)

- Explores level by level from the start using a queue.
- Returns the path with the **fewest edges**, treating every connection as
  equal. It does **not** consider edge costs, so its route is not necessarily
  the cheapest in metres — that is expected behaviour, and the UI labels BFS
  as a baseline for exactly this reason.
- Blocked connections are excluded from its neighbourhood expansion.

### Dijkstra's Algorithm

- Expands the lowest-cost frontier node from a priority queue (`heapq`),
  accumulating true cost `g(n)` from the start.
- Returns the **minimum-total-cost** route whenever edge costs are
  non-negative (always true here: base costs are positive distances and
  congestion only multiplies them upward).
- Ignores blocked connections. This is the default algorithm.

### A* Search

- Uses `f(n) = g(n) + h(n)`, where `h(n)` estimates the remaining cost to the
  goal. Implemented in `algorithms/astar.py` (`AStarPathfinder`) with
  selectable heuristic kind and scale:
  `h(n) = scale × distance(coord(n), coord(goal))`.
- **Euclidean, scale 1.0 (default):** because no edge costs less than the
  straight-line distance between its endpoints, this heuristic never
  overestimates on this dataset — it is admissible and consistent, so A*
  returns the same minimum cost as Dijkstra (verified, §5.4).
- **Zero heuristic:** `h(n) = 0` reduces A* to Dijkstra; also always optimal.
- **Manhattan / scale > 1.0:** can overestimate the true remaining distance,
  so optimality is **not guaranteed**. The Algorithm Lab labels these
  configurations accordingly. They still return valid routes (real paths on
  open edges with correctly recomputed costs) — just not provably cheapest.
- Full background: [`docs/ALGORITHMS.md`](docs/ALGORITHMS.md).

### 5.4 Verification

`python tools/verify_algorithms.py` checks every ordered pair of routable
locations (756 pairs) against independent Bellman–Ford and BFS oracles
implemented in the script itself, and writes
[`docs/ALGORITHM_VERIFICATION.md`](docs/ALGORITHM_VERIFICATION.md). Latest
results on the shipped dataset: Dijkstra, A* Euclidean ×1.0, A* zero, and BFS
(fewest edges) — **0 mismatches**; Euclidean admissibility/consistency —
**0 violations**; Manhattan suboptimal on 28/756 pairs, Euclidean ×1.5 on
53/756, never below the true optimum. The script exits non-zero if any
guaranteed configuration regresses.

## 6. Dynamic Environment Simulation

The Environment Simulator page (`components/environment_simulator.py`)
modifies the conditions the next calculations run under:

- **Connection picker** — choose any connection; its status (open/blocked),
  base cost ("cost with no congestion"), and endpoints are shown.
- **Block / Unblock** — a blocked edge is removed from
  `CampusMap.neighbors()`, so every algorithm routes around it; if it was the
  only connection, the destination becomes unreachable and the planner says
  so. All edges incident to one location can be blocked to demonstrate this.
- **Congest** — apply a congestion multiplier (default `2.0`, from
  `config.CONGESTION_MULTIPLIER`; adjustable per action) that multiplies the
  edge's current cost. Higher-cost edges become less attractive to Dijkstra/A*
  while BFS keeps counting hops. Congestion is simulated — there is no live
  traffic feed (Section 18).
- **Reset** — clears all blocks and cost overrides back to the shipped data.
- **Auto-recalculate** (planner option) — when on, changing the environment
  (or selections) replans immediately; when off, the planner detects the
  generation change on return and replans then. Either way, a displayed route
  always matches the current selections and environment.

The sidebar shows a persistent environment-status indicator (modified vs.
default dataset) so the simulation state is never invisible.

## 7. Route History and Analytics

### Recording

Every valid route calculation through the planner/simulator — including
searches that found no route — is recorded automatically with a unique
`search_id`, UTC timestamp, algorithm, source/destination (id + display
name), full path and path names, total cost, edge count, explored nodes,
execution time, a snapshot of the environment (blocked pairs and cost
overrides), and a found flag (`core/route_record.py`). Recording the same
`search_id` twice replaces the row (idempotent upsert — no duplicates) on
every backend.

The outcome is reported honestly in the planner: the **History** metric shows
`Saved` (recorded), `Not saved` (route calculated, history write failed — a
warning is shown and the route remains valid), or `Not recorded` (no history
backend configured). Database error details are never shown to users.

### Browsing: filtering, search, pagination

The Route History page (`components/route_history.py`) supports filtering by
algorithm, source, destination, and date range, plus free-text search over
record fields. Pagination happens **in the database**: page queries apply the
active filters in SQL with `LIMIT`/`OFFSET` (10/25/50/100 per page, default
25), so opening the page never loads the whole table — identically on
PostgreSQL, SQLite, and the in-memory backend. Filter options are derived
from database facets, not from loaded records. Individual records open a
detail view.

**Exports** (CSV and JSON download buttons, also available programmatically
via `RouteHistory.export_csv()` / `export_json()`) intentionally cover
**all records matching the active filters**, not just the visible page.
**Clear history** (with an explicit confirmation checkbox) empties the
backend — on a shared deployment this affects everyone (Section 19).

### Analytics

The Analytics Dashboard (`analysis/analytics.py`, `HistoryAnalytics`) computes
everything live from the stored records — nothing is hardcoded:

- **KPIs:** total searches, most-used algorithm, average execution time,
  average cost over found routes, most popular destination, most popular
  start.
- **Charts (7):** algorithm usage, searches over time, top destinations,
  top starts, average time by algorithm, average cost by algorithm, and
  search frequency by hour of day.
- Algorithm and date-range filters apply to all of the above.

Algorithm Lab runs (benchmarks and visualizations) are **not** recorded in
history or analytics; only planner/simulator calculations are.

## 8. System Architecture

Layered Streamlit monolith: pages/components render and collect input,
services orchestrate, core holds the graph and algorithms, and stores handle
persistence behind one interface.

```mermaid
flowchart TD
    USER["User in browser"]
    subgraph UI["Streamlit UI - app.py + components/"]
        SIDEBAR["Sidebar: navigation, environment status, storage label"]
        PLANNER["Route Planner"]
        SIM["Environment Simulator"]
        HISTPAGE["Route History / Analytics pages"]
        LAB["Algorithm Lab"]
    end
    subgraph SVC["Services"]
        RS["route_service.py<br/>RouteOutcome + replanning checks"]
        RH["route_history.py<br/>list_page, facets, exports"]
        HS["history_store.py<br/>PostgreSQL / SQLite / In-Memory"]
    end
    subgraph CORE["Core + Algorithms"]
        CM["CampusMap<br/>data/campus_map.json + session env changes"]
        ALG["BFS / Dijkstra / A* finders"]
        ENV["EnvironmentSimulator"]
    end
    DB[("PostgreSQL, SQLite<br/>or in-memory store")]
    USER --> UI
    PLANNER --> RS
    SIM --> ENV
    ENV --> CM
    RS --> ALG
    ALG --> CM
    RS --> RH
    HISTPAGE --> RH
    LAB --> ALG
    RH --> HS
    HS --> DB
```

| Layer | Responsibility |
|---|---|
| `app.py` | Startup, session-state initialisation, page dispatch, per-run graph rebuild |
| `components/` | The eight pages plus shared widgets, sidebar, and the shared stylesheet (`theme.py`) |
| `services/` | Route computation with persistence-outcome reporting (`route_service.py`), history API (`route_history.py`), backend stores (`history_store.py`) |
| `core/` | Graph model (`campus_map.py`, `models.py`), pathfinder base (`pathfinder.py`), environment state (`environment.py`), history record type (`route_record.py`) |
| `algorithms/` | BFS, Dijkstra, A* implementations |
| `analysis/` | History analytics, algorithm comparison/benchmarking, step-by-step directions |
| `visualization/` | Plotly map rendering with compact/detailed label placement (`map_view.py`) |

Further detail: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and
[`docs/INTERFACES.md`](docs/INTERFACES.md).

## 9. Technology Stack

| Component | Choice |
|---|---|
| Language / runtime | Python **3.11** (pinned in `.python-version`; CI and Docker use 3.11) |
| UI framework | Streamlit 1.69.0 |
| Data handling | pandas 3.1.2 |
| Charts / maps | Plotly 7.3.0 (interactive maps), Matplotlib 3.11.2 (static charts) |
| Database driver | psycopg2-binary 2.9.13 (PostgreSQL backend) |
| Testing | pytest 9.2.0, pytest-cov, Streamlit AppTest |
| Quality/security | Ruff (lint + format), Bandit, pip-audit |
| CI | GitHub Actions (`.github/workflows/ci.yml`) |
| Deployment | Streamlit Community Cloud, or the bundled Dockerfile |

Exact versions are pinned in `requirements.txt` (direct dependencies) with the
full transitive closure in `requirements.lock.txt` — see Section 12.

## 10. Database and Persistence

History uses a pluggable store (`services/history_store.py`) with identical
semantics on every backend: filtering, search, ordering, database-side
pagination, facets, counts, and idempotent upserts by `search_id`.

| Backend | Selected when | Persistence |
|---|---|---|
| PostgreSQL | A database URL is configured (env var or Streamlit secret) | Durable — survives redeploys/restarts, incl. ephemeral-filesystem hosts |
| SQLite (`data/route_history.db`) | Default when no URL is configured | Local runs, Docker with a volume, any host with a writable disk |
| In-memory | Automatic fallback if no persistent store can be opened at startup | Current session only |

**URL resolution order** (`resolve_database_url`): `ROUTE_HISTORY_DATABASE_URL`
env var → `DATABASE_URL` env var → Streamlit secret `history.database_url`
(or top-level `database_url`) → empty (SQLite). At startup, if the configured
store cannot be opened, the app falls back to in-memory history and keeps
working (`app.py`); if a database drops later, routing is unaffected and the
history/analytics pages show a generic error instead of crashing.

**Connection behaviour (PostgreSQL):** short-lived connections per operation
(suited to Neon's pooled endpoint), 10-second connect timeout, and
`sslmode=require` by default; explicit URL parameters always win (e.g.
`channel_binding=require` in Neon strings passes through untouched).
**Schema:** created automatically on first connect (`CREATE TABLE/INDEX IF
NOT EXISTS`, including a `(algorithm, timestamp)` index) — there is no
migration step and nothing is destructively migrated. All SQL is
parameterized; identifiers interpolated into SQL come only from module
constants (`docs/NEON_SETUP.md` explains the security review notes).

**Production setup, least-privilege roles, backup and recovery** (Neon
branches, point-in-time restore, `pg_dump`, in-app exports) are documented in
[`docs/NEON_SETUP.md`](docs/NEON_SETUP.md).

## 11. Project Structure

```text
AI-Campus-Pathfinding/
├── app.py                    # Streamlit entry point: startup + page dispatch
├── config.py                 # Paths, constants, theme colours, algorithm defaults
├── requirements.txt          # Pinned direct dependencies (Python 3.11)
├── requirements.lock.txt     # Full locked dependency set (install this)
├── pyproject.toml            # Ruff lint/format configuration
├── Dockerfile                # Container image (Python 3.11, port 8501)
├── .streamlit/
│   ├── config.toml           # Server/theme settings (light theme, port 8501)
│   └── secrets.toml.example  # Secret template — copy to secrets.toml (gitignored)
├── data/
│   ├── campus_map.json       # Campus graph dataset (generated, see tools/)
│   └── route_history.db      # SQLite history (created automatically; gitignored)
├── algorithms/               # BFS, Dijkstra, A* implementations
├── core/                     # CampusMap, models, pathfinder base, environment, records
├── services/                 # Route service, history service, history stores
├── analysis/                 # Analytics, comparison/benchmarking, directions
├── components/               # The eight pages + sidebar, shared UI, theme
├── visualization/            # Plotly campus map rendering
├── tools/
│   ├── build_campus_map.py   # Regenerate/validate data/campus_map.json
│   └── verify_algorithms.py  # Exhaustive 756-pair algorithm verification
├── tests/                    # pytest suite (incl. Streamlit AppTest page-boot tests)
└── docs/                     # Project documentation (below)
```

Key docs: [`docs/NEON_SETUP.md`](docs/NEON_SETUP.md) (database setup and
operations), [`docs/ALGORITHMS.md`](docs/ALGORITHMS.md),
[`docs/ALGORITHM_VERIFICATION.md`](docs/ALGORITHM_VERIFICATION.md),
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md),
[`docs/CAMPUS_DATA.md`](docs/CAMPUS_DATA.md),
[`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md), and
[`docs/CHANGELOG.md`](docs/CHANGELOG.md).

## 12. Installation and Local Setup

Requires **Python 3.11** (see `.python-version`).

```bash
# 1. Clone
git clone https://github.com/eayub006-source/AI-Campus-Pathfinding.git
cd AI-Campus-Pathfinding

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate          # macOS/Linux
# .venv\Scripts\Activate.ps1       # Windows PowerShell

# 3. Install dependencies — lockfile recommended (exact verified set)
pip install --upgrade pip
pip install -r requirements.lock.txt
# …or the pinned direct dependencies only:
# pip install -r requirements.txt
```

No further setup is needed for a local run: the campus graph loads from
`data/campus_map.json`, and history defaults to SQLite
(`data/route_history.db`, created on first use). Database-backed deployment
(PostgreSQL/Neon) is configuration-only — see Sections 13 and 17 and
[`docs/NEON_SETUP.md`](docs/NEON_SETUP.md).

To regenerate or validate the campus dataset after editing
`tools/build_campus_map.py`:

```bash
python tools/build_campus_map.py            # rewrite data/campus_map.json
python tools/build_campus_map.py --check    # validate only, change nothing
```

## 13. Environment Variables and Secrets Configuration

No credentials are stored in source code, ever. Configuration is resolved in
this order (`services/history_store.py`):

| Setting | Where | Purpose |
|---|---|---|
| `ROUTE_HISTORY_DATABASE_URL` | Environment variable | PostgreSQL URL for route history (highest precedence) |
| `DATABASE_URL` | Environment variable | Fallback PostgreSQL URL |
| `history.database_url` | Streamlit secret | PostgreSQL URL on Streamlit Community Cloud (top-level `database_url` also accepted) |
| `ROUTE_HISTORY_TEST_DATABASE_URL` | Environment variable (tests only) | Enables the opt-in live-database round-trip test; use a disposable database |

Example Streamlit secret (placeholders only — never commit the real value):

```toml
[history]
database_url = "postgresql://<user>:<password>@<endpoint>-pooler.<region>.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
```

Locally, put the same snippet in `.streamlit/secrets.toml` (already
gitignored; start from the committed `.streamlit/secrets.toml.example`) or
export `ROUTE_HISTORY_DATABASE_URL`. Leave everything unset to use SQLite.
Full production instructions: [`docs/NEON_SETUP.md`](docs/NEON_SETUP.md).

## 14. Running the Application

```bash
streamlit run app.py
```

Then open the local URL printed in the terminal (default
`http://localhost:8501`). `headless = true` and port `8501` are set in
`.streamlit/config.toml`. The sidebar's **History storage** indicator tells
you which backend is active (for example `PostgreSQL (persistent)` when a
database URL is configured, or the in-memory label if fallback kicked in).

## 15. Running Tests

```bash
# Full suite (319 tests collected on current main: 318 passed, 1 skipped —
# the skip is the opt-in live-database test below)
pytest -q

# With coverage (same gate as CI: fails below 90%)
pytest -q --cov=app --cov=components --cov=core --cov=services \
  --cov=algorithms --cov=analysis --cov=visualization --cov-fail-under=90
```

The suite includes Streamlit **AppTest** tests that boot every page, plus
unit tests for algorithms, graph invariants, environment simulation,
persistence outcomes, pagination, exports, and UI behaviour. One test is an
opt-in live PostgreSQL round-trip against a disposable database:

```bash
ROUTE_HISTORY_TEST_DATABASE_URL="postgresql://<disposable-url>" \
  python -m pytest tests/test_route_history.py -k roundtrip -q
```

## 16. Code Quality and CI/CD

GitHub Actions (`.github/workflows/ci.yml`, `contents: read` permissions,
Python 3.11, installs `requirements.lock.txt`) runs on every push and pull
request, in order:

1. `ruff check .` — lint (pycodestyle/Pyflakes/isort/Bugbear rules configured
   in `pyproject.toml`, line length 88, target Python 3.11)
2. `ruff format --check .` — formatting verified, not rewritten
3. `bandit -r app.py components core services algorithms analysis visualization`
   — static security scan of application code
4. `pip-audit -r requirements.lock.txt --ignore-vuln CVE-2026-137940` —
   dependency vulnerability audit (single documented ignore: the Pillow
   `ImageMath` CVE, which this app never reaches — it imports no image
   processing — and for which no fixed Pillow release exists yet; remove the
   ignore once a fixed release is in the lockfile)
5. Full pytest suite with coverage — **≥ 90% floor** (measured 93.3% locally
   on current main)

Run the same gates locally:

```bash
pip install ruff bandit pip-audit pytest-cov
ruff check .
ruff format --check .
bandit -r app.py components core services algorithms analysis visualization
pip-audit -r requirements.lock.txt --ignore-vuln CVE-2026-137940
python tools/verify_algorithms.py   # exhaustive algorithm verification (exit 0 = pass)
```

CI verifies quality and bootability; it deploys nothing.

## 17. Deployment Instructions

### Option A — Streamlit Community Cloud

1. Push the repository to GitHub (main branch) and connect the app at
   <https://share.streamlit.io>:
   repository → branch `main` → main file path `app.py`.
2. Python version comes from `.python-version` (**3.11**); dependencies
   install from `requirements.txt`. (For exact lockfile parity you can point
   the app's dependency file at `requirements.lock.txt` in advanced settings.)
3. For durable history, create a Neon PostgreSQL project and paste its
   **pooled** connection string into **Manage app → Settings → Secrets** as
   `history.database_url` (Section 13) — full steps, verification, and
   rollback in [`docs/NEON_SETUP.md`](docs/NEON_SETUP.md).
4. Reboot after saving secrets, then verify: sidebar storage indicator shows
   PostgreSQL, calculate a route, reopen Route History after a reboot, and
   cross-check the row in the Neon SQL Editor (query in the setup guide).

### Option B — Docker

The `Dockerfile` uses `python:3.11-slim`, installs `requirements.txt`, exposes
port 8501, and health-checks `/_stcore/health`:

```bash
docker build --build-arg APP_GIT_SHA=$(git rev-parse HEAD) -t ai-campus-pathfinding .
docker run -p 8501:8501 ai-campus-pathfinding
```

`APP_GIT_SHA` is optional; when set it is shown in the app footer so you can
confirm which commit is deployed. Mount a volume over `/app/data` (or set a
database URL) if SQLite history must survive container restarts.

### Post-deployment smoke check

1. App boots with no exception and shows the approximate-layout notice.
2. Route Planner: **Main Gate → Faculty Innovation & Technology Park (FITP)**
   with Dijkstra reports cost **1189.30 m** over **6 edges**, and Campus Lake
   is not offered as an endpoint.
3. A calculated route appears in Route History with History status `Saved`
   (when a persistent backend is configured).
4. For Docker: `docker ps` shows the container as healthy.

## 18. Data Accuracy, Assumptions and Limitations

- **Approximate campus model.** The dataset (`data/campus_map.json`, generated
  by `tools/build_campus_map.py`) models a real campus, but building
  positions and walkway paths are inferred, not surveyed: **28 of 29
  locations are marked `approximate`** confidence; only the lake obstacle is
  `verified` (modelled from published geo-coordinates). Treat distances and
  routes as demonstrative, not navigational. Details:
  [`docs/CAMPUS_DATA.md`](docs/CAMPUS_DATA.md).
- **No live data.** There is no GPS/pedestrian tracking and no live traffic
  feed. Congestion is a user-applied cost multiplier (default ×2.0), and
  blocked connections are manual — both exist to demonstrate replanning.
- **Graph assumptions.** The network is undirected (every connection is
  traversable both ways) with non-negative costs. Dijkstra/A* optimality
  relies on that; Manhattan and scaled A* heuristics are not guaranteed
  optimal (§5.4 quantifies how often: 28/756 and 53/756 pairs).
- **Landmarks are not routable.** The lake exists only as a drawn obstacle;
  it cannot be an endpoint and no edge routes through it.
- **Timings are indicative.** Execution times are milliseconds-scale and
  noisy. Comparisons use repeated runs (one discarded warm-up, then timed
  repetitions) reporting the median as the primary metric; memory usage is
  not measured anywhere in the app.
- **Ephemeral lab runs.** Algorithm Lab benchmarks/visualizations are not
  recorded in history or analytics.
- **Exports load all filtered records.** Correctness first: CSV/JSON export
  materialises every matching record (browsing stays paginated). At very
  large history sizes, prune via Clear history or SQL.
- **Dependency advisory.** `pip-audit` currently ignores CVE-2026-137940
  (Pillow `ImageMath`) for the reasons-documented in Section 16; revisit when
  a fixed Pillow is released.

## 19. Security Considerations

- **No authentication or per-user isolation.** Anyone who can open the app
  URL can view, filter, export, and clear the (shared) route history. Treat
  history contents — timestamps, endpoints, paths — as public, and do not
  deploy this as a system for sensitive movement data.
- **Credentials live only outside the repo:** environment variables or
  Streamlit secrets (Section 13). A leaked connection string should be
  rotated immediately (Neon console: reset the role password, update the
  secret).
- **Database access:** all SQL is parameterized (user values are bound
  parameters, never interpolated); PostgreSQL defaults to TLS
  (`sslmode=require`) with a 10 s timeout; the app needs only DML on the
  `route_history` table after creation — use the least-privilege role
  described in [`docs/NEON_SETUP.md`](docs/NEON_SETUP.md).
- **Error handling:** database failures produce generic user-facing messages;
  logs record only the exception type (and safe route metadata), never
  credentials, URLs, or secret values.
- **Supply chain:** dependencies are pinned/locked (Section 12) and audited
  in CI (Section 16).
- **Config hardening already on:** `headless = true`, usage-stats gathering
  disabled, minimal toolbar (`.streamlit/config.toml`).

## 20. Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| `streamlit: command not found` | Virtual environment not activated, or dependencies not installed — redo Section 12 |
| App serves an old Python (3.12+) and behaves oddly | The project targets **3.11** (`.python-version`); recreate the venv with Python 3.11 |
| Port 8501 already in use | Another Streamlit instance is running, or override with `streamlit run app.py --server.port 8502` |
| Sidebar storage label says SQLite/In-Memory in production | No database URL resolved — check secret name (`history.database_url`), env precedence (Section 13), and reboot after saving secrets |
| Storage disappeared after a redeploy (SQLite) | Expected on ephemeral filesystems: configure PostgreSQL (Sections 10/13/17) |
| History/Analytics page shows a database error, but routing works | Database unreachable/down: routing is unaffected by design; check the URL/host, Neon compute status and quotas ([`docs/NEON_SETUP.md`](docs/NEON_SETUP.md) troubleshooting) |
| Route shows History `Not saved` | The route calculation succeeded but the history write failed (backend down or read-only). Routing results remain valid; check server logs for the exception type |
| Postgres errors mention SSL/TLS | Keep `sslmode=require` (the app default) and, for Neon, `channel_binding=require` in the URL; explicit URL parameters always win |
| `too many connections` (PostgreSQL) | Direct (non-pooled) string in use — switch to the `-pooler` pooled string |
| First request after idle is slow | Neon scale-to-zero wake-up (seconds); subsequent requests are fast |
| `ruff format --check` fails locally | Run `ruff format .` and commit the result — CI verifies formatting |
| One test skipped (`roundtrip`) | Expected: the live-database test is opt-in via `ROUTE_HISTORY_TEST_DATABASE_URL` (Section 15) |
| Campus Lake offered/clickable as endpoint | Not by design — landmarks are never endpoints; if a custom dataset marks it walkable, routing will treat it as a normal node |

## 21. Future Improvements

Not implemented today — directions grounded in existing design docs:

- **Authentication and per-user history** (currently a shared, public history).
- **Multi-floor / indoor routing and a real map-tile basemap** — feasibility,
  data requirements, and licensing analysis already sketched in
  [`docs/MULTI_FLOOR_AND_REAL_MAP.md`](docs/MULTI_FLOOR_AND_REAL_MAP.md);
  blocked on verified floor/survey data, which has to be collected first.
- **Live congestion/traffic feeds** in place of manual multipliers, and
  sensor/GPS-driven replanning.
- **History retention/archival** policies for very large deployments.
- Additional heuristics and comparison views on top of the existing
  guarantee-labelling machinery.

## 22. License and Acknowledgements

Released under the **MIT License** — see [`LICENSE`](LICENSE).

The campus dataset is an approximate model of the PAF-IAST Haripur campus
(became part of this project's academic origin); positions and paths are
inferred rather than surveyed, as documented in
[`docs/CAMPUS_DATA.md`](docs/CAMPUS_DATA.md). Thanks to the contributors
listed in `LICENSE` and to the open-source projects this demo stands on —
Streamlit, Plotly, pandas, and PostgreSQL/Neon.
