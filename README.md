# AI Campus Pathfinding

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![Framework](https://img.shields.io/badge/UI-Streamlit-FF4B4B.svg)](https://streamlit.io/)
[![Tests](https://img.shields.io/badge/tests-pytest-green.svg)](https://docs.pytest.org/)
[![License](https://img.shields.io/badge/license-MIT-lightgrey.svg)](LICENSE)

An interactive web application that models the **PAF-IAST Haripur campus**
(Pak-Austria Fachhochschule: Institute of Applied Sciences and Technology,
Mang, Khanpur Road) as a **weighted graph** and finds, visualizes, and
compares routes using **BFS**, **Dijkstra's algorithm**, and **A\* search**.
Users can simulate blocked corridors and congestion, then watch the
recommended route change in real time. Every route calculation is stored in a
persistent route history (**Recent Routes**), and **Analytics** turns that
history into KPIs and charts.

> **Academic project.** Course: **COMP-212L — Programming for AI Lab**
> Institution: **Pak-Austria Fachhochschule: Institute of Applied Sciences and
> Technology**, School of Computing Sciences.

---

## ⚠️ Simulation disclaimer

This application uses an **approximate** PAF-IAST campus layout. No public
source publishes building-level coordinates or a walkable-path map for the
campus, so building positions and pedestrian paths are inferred from official
facility descriptions and anchored to the campus coordinate and Mang Lake
(see [`docs/CAMPUS_DATA.md`](docs/CAMPUS_DATA.md)). Every location and
connection carries a `confidence` flag — only Campus Lake is `verified`; all
else is `approximate`. Campus Lake is a non-walkable landmark: drawn on the
map but never routed through. The app does **not** provide real GPS
positioning, live pedestrian tracking, real-time campus traffic, or
officially surveyed navigation data.

---

## Table of contents

- [Problem statement](#problem-statement)
- [Objectives](#objectives)
- [Key features](#key-features)
- [Technology stack](#technology-stack)
- [Architecture](#architecture)
- [Directory structure](#directory-structure)
- [Algorithms](#algorithms)
- [Installation](#installation)
- [Running the application](#running-the-application)
- [Running the tests](#running-the-tests)
- [Route History & Analytics](#route-history--analytics)
- [Modifying the campus data](#modifying-the-campus-data)
- [Project status & milestones](#project-status--milestones)
- [Known limitations](#known-limitations)
- [Future improvements](#future-improvements)
- [Team contributions](#team-contributions)
- [License](#license)

---

## Problem statement

Finding an efficient route between buildings, classrooms, laboratories, and
offices is difficult when walkways have **different travel costs**, are
**blocked**, or experience **congestion**. A fixed route cannot respond
intelligently when the campus environment changes.

This project models the campus as a weighted graph and implements three search
strategies so that route choices can be compared fairly under changing
conditions.

---

## Objectives

1. Model the PAF-IAST Haripur campus as a graph with named locations and
   walkable connections stored in a structured, confidence-flagged data file.
2. Implement **BFS**, **Dijkstra**, and **A\*** as independent, testable modules.
3. Let users select a start location, destination, and algorithm, then display
   the route and its metrics.
4. Simulate environmental changes (blocked connections, congestion) and
   recompute routes.
5. Compare the algorithms on the same scenario and explain their differences.
6. Persist route requests and results to CSV/JSON for later analysis.
7. Validate all inputs and handle edge cases gracefully.

---

## Key features

- **Interactive campus graph** rendered with Plotly, with start/destination and
  the selected route highlighted; blocked edges and congestion are visually
  distinguishable. A sidebar **Compact map labels** toggle reduces label
  density on small screens (Streamlit cannot reliably report viewport width,
  so this is user-selected, never automatic): only start, destination, route
  and landmark labels are drawn, while all markers and hover details remain.
- **Explore Campus** — find a place, see its description, position
  confidence, and direct walkways, and start a route to or from it.
- **Plan a Route** with start/destination/algorithm selection and a full
  results panel (route, cost, edges, explored nodes, execution time). The
  route replans live: changing start, destination, or algorithm — or
  blocking/congesting a connection in the Environment Simulator — refreshes
  the cached route (or reports no route) instead of showing stale results.
- **How it was found** — replay, on the campus map, how the chosen algorithm
  found the planned route, with a plain explanation of each step.
- **Recent Routes** — every valid calculation is recorded with a unique ID,
  timestamp, environment snapshot, and metrics. Search, filter (algorithm,
  source, destination, date), inspect full paths, export CSV/JSON, and clear
  with confirmation.
- **Analytics** — six KPI cards and seven charts computed from real
  history records, with algorithm and date-range filters and empty states.
- **Environment Simulator** — block/unblock connections, apply congestion,
  reset the environment, and recompute an existing route.
- **Route Intelligence** (in Analytics) — BFS, Dijkstra, and A* side by side on
  the same scenario (path cost, path length, explored nodes, median execution
  time after a warm-up run), plus A* heuristic experiments (Euclidean /
  Manhattan / scaled / zero) labelled with their optimality guarantees.
- **Technical documentation** (in About & Documentation) — how each algorithm
  explores the graph, with pseudocode, complexity notes, and a step-by-step
  walkthrough (explored/current/final path; blocked connections dashed red,
  congested connections dotted amber), plus architecture, persistence, and
  simulation notes. Comparisons and replays are educational and ephemeral: they
  are **not** recorded in Recent Routes or the history charts. The shared
  result interface is defined in `docs/INTERFACES.md`.
- **Route directions** — each planned route comes with step-by-step
  directions (per-leg approximate distance, cumulative distance, compass
  direction, and turn cues) derived purely from graph data, plus a
  `.txt` download. Bearings approximate the approximate layout; see
  `docs/INTERFACES.md` §6.
- **Robust validation** — invalid locations, duplicate IDs, missing endpoints,
  negative costs, malformed JSON, unreachable destinations, and identical
  start/destination are all handled without crashing.

---

## Technology stack

| Layer | Technology |
| --- | --- |
| Language | Python 3.11 (pinned — see `.python-version`) |
| Web interface | Streamlit |
| Numerical / data | Pandas |
| Visualization | Matplotlib, Plotly |
| Algorithms | Custom Python implementations using `heapq` |
| Persistence | JSON, CSV, SQLite (optional PostgreSQL) |
| Testing | Pytest |
| Version control | Git + GitHub |

---

## Architecture

The application follows a modular, object-oriented design with a strict
separation of concerns:

```
UI (Streamlit components)  →  services  →  core graph + algorithms  →  data files
```

- **`core/`** — the domain model: `CampusMap`, `Pathfinder` interface,
  `EnvironmentSimulator`, `RouteResult`, and `RouteRecord`.
- **`algorithms/`** — independent, UI-free implementations of BFS, Dijkstra,
  and A\*.
- **`services/`** — orchestration (`route_service`), persistence
  (`route_history` + `history_store`), and the shared result adapter
  (`result_adapter`).
- **`analysis/`** — `RouteAnalyzer` for metrics and `HistoryAnalytics` for
  dashboard data.
- **`visualization/`** — Plotly rendering of the campus graph.
- **`components/`** — Streamlit UI panels (sidebar, dashboard, planner,
  history, analytics, simulator, documentation).
- **`data/`** — editable campus map and persisted route history.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for module responsibilities
and [`docs/INTERFACES.md`](docs/INTERFACES.md) for the shared result contract.

---

## Directory structure

```
AI-Campus-Pathfinding/
├── app.py                     # Streamlit entry point
├── config.py                  # Central configuration & paths
├── requirements.txt
├── README.md
├── .gitignore
├── LICENSE
│
├── algorithms/
│   ├── __init__.py
│   ├── bfs.py
│   ├── dijkstra.py
│   └── astar.py
│
├── core/
│   ├── __init__.py
│   ├── campus_map.py
│   ├── pathfinder.py
│   ├── environment.py
│   ├── models.py
│   └── route_record.py
│
├── data/
│   ├── campus_map.json
│   ├── route_history.db        # SQLite store (created at runtime)
│   ├── route_history.csv       # export (generated)
│   └── route_history.json      # export (generated)
│
├── visualization/
│   ├── __init__.py
│   └── map_view.py
│
├── analysis/
│   ├── __init__.py
│   ├── route_analyzer.py
│   └── analytics.py
│
├── services/
│   ├── __init__.py
│   ├── route_service.py
│   ├── route_history.py
│   ├── history_store.py
│   └── result_adapter.py
│
├── components/
│   ├── __init__.py
│   ├── ui.py
│   ├── theme.py               # shared stylesheet
│   ├── sidebar.py
│   ├── dashboard.py           # Overview
│   ├── explore_campus.py
│   ├── route_planner.py
│   ├── route_history.py
│   ├── analytics.py
│   ├── environment_simulator.py
│   ├── route_intelligence.py  # comparison section of Analytics
│   ├── technical_docs.py      # reference section of About
│   └── about.py
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_bfs.py
│   ├── test_dijkstra.py
│   ├── test_astar.py
│   ├── test_campus_map.py
│   ├── test_environment.py
│   ├── test_route_history.py
│   ├── test_analytics.py
│   ├── test_result_adapter.py
│   ├── test_paf_iast_dataset.py
│   ├── test_ui_redesign.py
│   └── test_app_ui.py
│
├── tools/
│   └── build_campus_map.py      # regenerate + validate data/campus_map.json
│
├── docs/
│   ├── CAMPUS_DATA.md
│   ├── ARCHITECTURE.md
│   ├── ALGORITHMS.md
│   ├── ALGORITHM_COMPARISON_AND_VISUALIZATION.md
│   ├── INTERFACES.md
│   ├── DEVELOPMENT.md
│   ├── MULTI_FLOOR_AND_REAL_MAP.md
│   └── CHANGELOG.md
│
├── Dockerfile
├── .dockerignore
├── .python-version
└── .streamlit/
    └── config.toml
```

---

## Algorithms

All algorithms return a **consistent result structure**: found status, path,
total cost, number of edges, explored nodes, and execution time.

### Breadth-First Search (BFS)

- Explores the graph level by level using a **queue**.
- Returns the path with the **fewest edges** when edges are treated as
  unweighted.
- **Baseline only** — it is *not* a minimum weighted-cost optimizer.

### Dijkstra's algorithm

- Uses a **priority queue** (`heapq`) to expand the lowest-cost node.
- Returns the **minimum-total-cost** route for graphs with **non-negative**
  edge weights.
- Ignores blocked connections.

### A\* search

- Uses **f(n) = g(n) + h(n)**, where `g(n)` is accumulated cost and `h(n)`
  estimates the remaining cost.
- With an **admissible** heuristic (never overestimating), A\* returns the same
  minimum cost as Dijkstra.
- The heuristic and its assumptions are documented in
  [`docs/ALGORITHMS.md`](docs/ALGORITHMS.md).
- **Verified guarantees:** `tools/verify_algorithms.py` checks all 756
  ordered location pairs against independent oracles (report:
  [`docs/ALGORITHM_VERIFICATION.md`](docs/ALGORITHM_VERIFICATION.md)).
  Euclidean at scale 1.0 is admissible and consistent — always optimal.
  Manhattan (28/756 suboptimal) and Euclidean ×1.5 (53/756) are labelled
  non-guaranteed in the UI; they never return an invalid or
  below-optimal route.

| Algorithm | Optimizes | Weights | Data structure |
| --- | --- | --- | --- |
| BFS | Fewest edges | Unweighted | Queue |
| Dijkstra | Minimum total cost | Non-negative | Priority queue |
| A\* | Minimum total cost | Non-negative + heuristic | Priority queue |

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/<your-organization>/AI-Campus-Pathfinding.git
cd AI-Campus-Pathfinding
```

### 2. Create and activate a virtual environment

```bash
# Using venv
python -m venv .venv

# Activate on macOS/Linux
source .venv/bin/activate

# Activate on Windows (PowerShell)
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

The direct dependencies in `requirements.txt` are pinned to exact
versions. For a byte-identical environment — the full transitive set
the test suite and CI run — install the lockfile instead:

```bash
pip install -r requirements.lock.txt
```

Requires Python 3.11 (see `.python-version`); the lockfile was
generated and verified on CPython 3.11.

---

## Running the application

```bash
streamlit run app.py
```

Then open the local URL printed in the terminal (default
`http://localhost:8501`). The app creates its data directories automatically,
so no additional setup is required.

---

## Running the tests

```bash
# From the project root, with the virtual environment activated
pytest -v
```

To include coverage (the same gate CI enforces, ≥ 90%):

```bash
pip install pytest-cov
pytest -q --cov=app --cov=components --cov=core --cov=services \
  --cov=algorithms --cov=analysis --cov=visualization --cov-fail-under=90
```

The project also gates on lint, formatting, security scanning, and
dependency auditing (see `pyproject.toml` and
`.github/workflows/ci.yml`):

```bash
ruff check .
ruff format --check .
bandit -r app.py components core services algorithms analysis visualization
pip-audit -r requirements.lock.txt --ignore-vuln CVE-2026-137940
python tools/verify_algorithms.py   # exhaustive 756-pair algorithm verification
```

The single `--ignore-vuln` entry is documented in the CI workflow: it is
Pillow's `ImageMath` CVE, which this app never reaches (it imports no
image-processing code), and no fixed Pillow release exists yet.

---

## Deployment

The application is a standard Streamlit app and needs no external services.
Three deployment methods are configured in this repository:

| Method | Evidence in repo |
| --- | --- |
| Streamlit Community Cloud | `app.py` entry point, `requirements.txt`, `.streamlit/config.toml` |
| Docker | `Dockerfile` (Python 3.11, port 8501, `/_stcore/health` healthcheck) |
| Any Python host | `streamlit run app.py` with `$PORT`, `.python-version` pins 3.11 |

### Option A — Streamlit Community Cloud (simplest)

1. Push the repository to GitHub (public or private).
2. Go to **https://streamlit.io/cloud** → **New app**.
3. Select the repository, branch `main`, and main file `app.py`.
4. Deploy. Streamlit Cloud installs `requirements.txt` automatically and runs
   `streamlit run app.py`.

> **History persistence on Streamlit Cloud:** the platform's filesystem is
> ephemeral, so the default SQLite file under `data/` does **not** survive
> redeploys. Production uses Neon PostgreSQL: the driver
> (`psycopg2-binary`) is already in `requirements.txt` — create the Neon
> project, paste its **pooled** connection string into the app's secrets
> as `history.database_url`, and history survives restarts. Full
> step-by-step runbook: [`docs/NEON_SETUP.md`](docs/NEON_SETUP.md).
> Without a database URL the app still runs, falling back to SQLite
> locally / in-memory on ephemeral hosts.

### Option B — Docker

```bash
docker build --build-arg APP_GIT_SHA=$(git rev-parse HEAD) -t campus-pathfinding .
docker run --rm -p 8501:8501 -v campus_history:/app/data campus-pathfinding
```

Then open `http://localhost:8501`. Mounting a volume at `/app/data` keeps the
SQLite history across container restarts. The image healthcheck polls
`/_stcore/health` every 30s.

### Option C — Any Python host (Render, Railway, Fly, a VPS)

- **Build/run command:** `streamlit run app.py --server.port=$PORT --server.address=0.0.0.0`
- **Environment:** Python 3.11 (pinned via `.python-version` and `requirements.lock.txt`)
- **Dependencies:** `pip install -r requirements.lock.txt` (or `requirements.txt`)

### Identifying the deployed commit

`python -c "import config; print(config.runtime_commit_label())"` prints the
commit of a build (or `Commit: unknown`). It is not shown in the app. The value
is resolved, in order, from: a Streamlit secret / environment variable
`APP_GIT_SHA` (set this on Streamlit Community Cloud to the deployed commit),
common provider variables (`GIT_SHA`, `COMMIT_SHA`, `GITHUB_SHA`,
`RENDER_GIT_COMMIT`, `VERCEL_GIT_COMMIT_SHA`), then a local `.git/HEAD`.
Container images exclude `.git`, so Docker deployments should pass
`--build-arg APP_GIT_SHA=...` as shown above. If none is available it
honestly prints `unknown` — compare it with `main` before assuming the live
app is up to date.

### Post-deployment smoke checks

After any deploy, verify:

1. The app boots with no exception and shows the Overview map.
2. Plan a Route: Main Gate → Faculty Innovation & Technology Park (FITP)
   with Dijkstra reports cost **1189.30** over **6** edges, and Campus Lake
   is not offered as an endpoint.
3. The build commit matches the intended `main` commit (see above).
4. For Docker: `docker ps` shows the container as healthy.

CI (`.github/workflows/ci.yml`) runs Ruff lint/format checks, Bandit,
`pip-audit`, and the full pytest/AppTest suite with a 90% coverage floor
on every push and pull request; it verifies quality and bootability but
does not deploy.

### Verification status

The deployment *configuration* above is reviewed against the repository and
the app is smoke-tested locally (Streamlit starts; `/_stcore/health` returns
`ok`). **No live deployment is claimed by this repository:** there is no
deployment URL or provider configuration committed here, so the health of any
hosted instance — and whether it runs the latest `main` — must be verified by
the project owner against the actual deployment (URL + build commit).

### Configuration files

| File | Purpose |
| --- | --- |
| `requirements.txt` | Pinned direct dependencies |
| `requirements.lock.txt` | Full locked dependency set — install this for reproducibility |
| `.streamlit/config.toml` | Streamlit server/theme settings |
| `.python-version` | Pinned Python version (3.11) |
| `Dockerfile` | Container image (incl. deployed-commit build arg) |
| `.github/workflows/ci.yml` | CI quality gate: Ruff, Bandit, pip-audit, tests + coverage (deploys nothing) |
| `config.py` | Application paths, constants, and the undirected-graph rule |

---

## Route History & Analytics

Every valid route calculation is recorded automatically — including searches
that found no route — with a unique `search_id`, UTC timestamp, algorithm,
source/destination (id + display name), full path, cost, edge count, explored
nodes, execution time, a snapshot of the environment (blocked / congested
connections), and a found flag.

Plan a Route and the Environment Simulator report the outcome honestly:
the **History** metric shows `Saved`, `Not saved` (with a warning that
the route was calculated but not recorded), or `Not recorded` (no
history configured). A failed history write never breaks routing — the
route is still shown, and database error details are never displayed
(only generic messages; exception types are logged server-side).

**Storage.** History uses a pluggable store:

| Backend | When it is used | Persistence |
| --- | --- | --- |
| SQLite (`data/route_history.db`) | Default; standard library, no extra dependencies | Local runs, Docker with a volume, any VPS |
| PostgreSQL | When `ROUTE_HISTORY_DATABASE_URL` or `DATABASE_URL` is set (env var or Streamlit secret) | Durable on platforms with an ephemeral filesystem |
| In-memory | Automatic fallback if no persistent store can be opened | Current session only |

No credentials are stored in source. The PostgreSQL driver
(`psycopg2-binary`) ships in the pinned dependency set; enabling
PostgreSQL is just a matter of setting the URL. For the production Neon
setup — including least-privilege roles, backup/recovery, and manual
verification steps — see [`docs/NEON_SETUP.md`](docs/NEON_SETUP.md):

```bash
export ROUTE_HISTORY_DATABASE_URL="postgresql://user:pass@host:5432/dbname?sslmode=require"
```

**Exports.** The Recent Routes page exports the current (filtered) records to
**CSV** and **JSON**. `RouteHistory.export_csv()` / `export_json()` are also
available programmatically. The history table itself is paginated **in the
database** (selectable page size; filtering, search, and ordering are
applied server-side on PostgreSQL, SQLite, and in-memory backends alike),
while exports always cover *all* records matching the active filters —
not just the visible page.

**Analytics.** The dashboard derives six KPIs (total searches, most-used
algorithm, average execution time, average route cost, most popular destination,
most popular start) and seven charts (algorithm usage, searches over time, top
destinations, top starts, average time by algorithm, average cost by algorithm,
search frequency by hour) from the stored records, with algorithm and date-range
filters. Nothing is hardcoded. Filter options (algorithms, locations) are
derived from database facets, so opening Analytics does not need to load
the full history.

---

## Modifying the campus data

The campus is **data-driven**. The shipped dataset is generated by
`tools/build_campus_map.py` — edit its `NODES`/`EDGES` tables and regenerate
rather than hand-editing the JSON:

```bash
python tools/build_campus_map.py            # regenerate data/campus_map.json
python tools/build_campus_map.py --check    # validate only
```

The shipped PAF-IAST dataset contains **29 locations** and **43 connections**:
28 walkable locations plus Campus Lake as a non-walkable landmark (39 routable
connections; 4 lakeside edges are drawn for context only). The walkable graph
is connected, edge costs are approximate metres (straight-line × detour
factor ≥ 1, keeping A\* admissible), and no path passes through a building or
the lake. See [`docs/CAMPUS_DATA.md`](docs/CAMPUS_DATA.md) for provenance,
confidence flags, and validation rules.

Each location has a unique `id`, a `name`, a `category`, `x`/`y` in metres
(local tangent plane), optional `latitude`/`longitude`, a `confidence`
(`verified`/`approximate`), a `source`, and a `walkable` flag. Each connection
has `source`, `destination`, `base_cost` (approximate metres), `status`
(`open`/`blocked`), `confidence`, and `evidence`.

> The graph is **undirected**; every connection can be traversed in both
> directions at the same cost. This rule is applied consistently throughout the
> application.

See [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md) for the exact schema and
validation rules.

---

## Project status & milestones

| Milestone | Scope | Status |
| --- | --- | --- |
| 1 | GitHub repository & project scaffolding | ✅ Complete |
| 2 | Campus graph data model & OOP architecture | ✅ Complete |
| 3 | BFS, Dijkstra, A\* implementations | ✅ Complete |
| 4 | Algorithm unit tests & validation | ✅ Complete (50 tests) |
| 5 | Interactive campus graph visualization | ✅ Complete |
| 6 | Route Planner interface | ✅ Complete |
| 7 | Environment Simulator | ✅ Complete |
| 8 | Algorithm Comparison & Visualization | ✅ Complete (comparison merged via PR #5; visualization integrated into `main` via PR #6, including hardening and tests) |
| 9 | Analytics & Route History | ✅ Complete (history + analytics + shared interface) |
| 10 | UI refinement, documentation & final testing | ✅ Complete |
| 11 | PAF-IAST real-campus dataset (approximate, confidence-flagged) | ✅ Complete (merged via PR #2) |

---

## Known limitations

- Approximate PAF-IAST layout only — building positions/paths are inferred, not surveyed; no real GPS or live traffic data.
- Congestion is a configurable cost multiplier, not a live sensor feed.
- Execution times are small and noisy; they are measured and reported but not
  treated as rigorous benchmarks. Comparison timing uses one discarded
  warm-up run plus repeated timed runs, reporting the **median** time as the
  primary metric (the mean is retained for continuity); visualization/rendering
  overhead is never included. Memory usage is not measured anywhere in the
  application.
- Single-user, with no authentication: anyone who can open the app URL can
  view, filter, export, and clear the shared route history (there is no
  per-user isolation), so treat history contents as public. On Streamlit
  Community Cloud the default SQLite history is **not** durable across
  redeploys unless a PostgreSQL `DATABASE_URL` is configured (see
  Deployment).
- Algorithm comparisons and search replays are ephemeral by design:
  they are not recorded in Recent Routes or the history charts, and their median
  timings are indicative only.

---

## Future improvements

- Live re-planning while the environment changes (event-driven updates).
- Additional heuristics and a heuristic comparison view.
- Multi-floor / weighted-indoor navigation.
- Export of route directions as step-by-step instructions.
- Optional real map tiles as a background layer.

---

## Team contributions

| Member | Roll No. | Section | Primary responsibilities |
| --- | --- | --- | --- |
| Eshal Ayub | B25F1061AI100 | BS AI | Route History system, Analytics Dashboard, and UI/UX refinement; shared result interface; persistence and export. |
| Momna Khalid | B25F1181AI106 | BS AI | Algorithms (BFS/Dijkstra/A\*), algorithm comparison, benchmarking, and Algorithm Lab; data preparation and testing. |
| Third member | TBC | BS AI | Backend / interface integration & visualization (Streamlit), route visualization, integration testing. |

> Role splits identify primary ownership, not permission to work in isolation.
> All members review each other's code and share understanding of the system.

---

## License

This project is released under the **MIT License** — see [`LICENSE`](LICENSE).
The repository is intended to be **private** for academic use.
