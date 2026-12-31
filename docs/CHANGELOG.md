# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---


## [Unreleased]

### Changed (navigation and branding)
- The app is now named "AI Campus Pathfinding" throughout the interface.
- New navigation: Overview, Explore Campus, Plan a Route, Recent Routes,
  Environment Simulator, Analytics, About & Documentation.
- The Algorithm Lab page is gone, its content is not: explanations, pseudocode,
  and the step-by-step walkthrough are in About & Documentation; comparisons and
  heuristic experiments are in Analytics under Route Intelligence.
- About & Documentation is rebuilt around cards and tabs. All disclaimers stay.
- The sidebar holds only navigation, environment status, and the map label
  toggle. Storage status is on Recent Routes.

- The interface no longer shows the institution name, the approximate-layout
  notice under each map, the footer, or the "Normal" status. Accuracy limits are
  in About & Documentation; sources stay in the dataset and
  `docs/CAMPUS_DATA.md`.
- The dataset, README, and docs no longer name the institution. Coordinates,
  connections, and costs are unchanged.

### Added (navigation and branding)
- Explore Campus: look up a place and start a route to or from it.
- Plan a Route can replay on the map how the route was found.

### Fixed (navigation and branding)
- Leaving the planner no longer resets the chosen start, destination, and
  algorithm. Before, the Environment Simulator could recalculate Main Gate to
  Library instead of the route on screen.

### Changed (interface redesign)
- New light theme: off-white canvas, charcoal text, restrained blue and green
  accents. The palette lives in `config.py` and the stylesheet in
  `components/theme.py`.
- Route Planner is now a search bar, a large map, and a route details panel
  with an A-to-B itinerary. The panel stacks below the map on narrow screens.
- An unreachable destination now explains why and links to the Environment
  Simulator.
- Campus map: A/B endpoint markers, a scale bar instead of axes, an HTML legend
  that wraps, and label spacing that accounts for the map's width.
- Analytics separates algorithm performance from route activity, and each
  algorithm keeps one colour everywhere. The usage pie is now a bar chart.

### Fixed (interface redesign)
- The Overview page no longer shows raw database error text when route history
  cannot be read.

### Added (production hardening)
- Honest persistence outcomes: route searches now report Saved / Not
  saved / Not recorded instead of claiming every route was recorded.
  Database errors shown to users are generic (exception types are logged
  server-side without credentials), and routing never depends on history
  availability. `search_id` idempotent upserts are unchanged.
- Database-side pagination, filtering, search, ordering, and facets for
  Route History across PostgreSQL, SQLite, and in-memory backends alike;
  CSV/JSON export still covers all filtered records.
- `tools/verify_algorithms.py` + `docs/ALGORITHM_VERIFICATION.md`:
  exhaustive verification of all 756 ordered location pairs against
  independent Bellman-Ford/BFS oracles, including heuristic
  admissibility/consistency and blocked/congested behaviour.

### Changed (reproducibility and CI quality)
- Dependencies pinned in `requirements.txt` with a full lockfile
  (`requirements.lock.txt`, Python 3.11, verified end-to-end from a
  clean install).
- CI now runs Ruff lint + format check, Bandit, `pip-audit` (one
  documented Pillow ignore — see the workflow), and the full test suite
  with a 90% coverage floor. Ruff formatting applied tree-wide; genuine
  findings fixed instead of suppressed (including a Python <3.12
  f-string `SyntaxError` in the dataset builder tool).

### Added (database operations documentation)
- `docs/NEON_SETUP.md`: least-privilege app role, backup/recovery
  (in-app exports, Neon branches, point-in-time restore, `pg_dump`),
  and manual verification steps for schema/indexes and TLS.

### Added (campus/multi-floor readiness)
- Dataset invariant tests: edge-cost admissibility for the Euclidean
  heuristic, Campus Lake never a routing neighbour, per-location
  provenance/coordinate validity, and all walkable locations offered as
  endpoints.
- `docs/MULTI_FLOOR_AND_REAL_MAP.md`: feasibility/architecture for
  multi-floor routing and an OSM/Leaflet basemap (licensing, tile-policy
  and cost notes). Neither feature is implemented — both are blocked on
  verified data, which the document specifies; no floor or surveyed
  coordinates were invented.

### Fixed (persistence hardening)
- PostgreSQL upserts now replace the whole row on `search_id` conflict
  (matching SQLite `INSERT OR REPLACE` and in-memory semantics) instead of
  updating only the timestamp; connections use a 5 s `connect_timeout`
  unless the URL sets one.
- History reads (`list_records`, `count`, `summary`, exports) now surface
  store failures as `RouteHistoryError`, and the Route History / Analytics
  pages display a clear error instead of crashing when the database is
  unavailable. Routing itself never depends on history availability.

### Fixed (live replanning)
- Changing the Route Planner's start, destination, or algorithm (including
  Swap), or returning to the planner after a simulator environment change,
  now replans automatically instead of displaying the previous cached route.
  `result_needs_replan()` / `path_is_valid()` in `services/route_service.py`
  detect selection changes and blocked legs; an environment-generation stamp
  catches simulator changes made with auto-recalculate off.

### Added (route directions)
- `analysis/route_directions.py` builds structured step-by-step directions
  (per-leg and cumulative distances, compass bearings, turn cues, congestion
  annotations) from graph data only; the Route Planner renders them with a
  `.txt` download. Bearings approximate the approximate campus layout.

### Added (heuristic comparison)
- `AStarPathfinder` now supports `heuristic_kind` (`euclidean` / `manhattan`
  / `zero`) alongside `heuristic_scale`; `ComparisonEngine.heuristic_comparison()`
  compares Dijkstra against four A* configurations with per-row
  optimality-guarantee labels, rendered live in the Algorithm Lab. Manhattan
  and scaled (>1.0) configurations are explicitly labelled as not guaranteed
  optimal.

### Added (Neon production PostgreSQL)
- Activated `psycopg2-binary` in `requirements.txt` for the PostgreSQL
  backend. Connections now default to `sslmode=require` (Neon rejects
  plaintext) with a 10 s `connect_timeout`, always respecting explicit
  URL parameters (`channel_binding` passes through untouched). Added an
  opt-in live round-trip test (`ROUTE_HISTORY_TEST_DATABASE_URL`), a
  `.streamlit/secrets.toml.example` template, and the operator runbook
  `docs/NEON_SETUP.md`. No schema changes; SQLite and in-memory backends
  are unchanged.

### Changed (comparison benchmarking)
- `ComparisonEngine` now performs one untimed warm-up run per algorithm,
  then collects the requested timed repeats and reports the **median**
  execution time as the primary metric (`Median time (ms)`), with the mean
  retained as `Avg time (ms)` for backward compatibility. All algorithms
  use identical inputs; visualization overhead is never measured.

### Added (compact map labels)
- Optional compact label mode for small screens, controlled by the sidebar
  "Compact map labels" toggle (user-selected; Streamlit exposes no reliable
  viewport width). The Plotly campus map then labels only start, destination,
  route nodes and landmarks; the Matplotlib visualizer numbers only
  explored/current/path nodes. Markers, hover details and the default
  full-label desktop rendering are unchanged.

### Added (deployment readiness)
- Deployed-commit identification: the app footer now shows
  `Commit: <short-sha>` via `config.runtime_commit_label` (`APP_GIT_SHA`
  secret/env or Docker `--build-arg`, provider env vars, then local
  `.git/HEAD`; honestly `unknown` otherwise).
- CI smoke gate (`.github/workflows/ci.yml`) runs the full pytest/AppTest
  suite on push/PR. README/DEVELOPMENT deployment docs now list the
  configured methods, smoke checks, and verification status. No live
  deployment is claimed: no deployment URL/provider access is in the repo.

### Added (Algorithm Lab visualization)
- Step-by-step search visualization in the Algorithm Lab (BFS, Dijkstra, A*),
  integrated from `feature/momna-visualization` (commits `efeb0f3`, `9345eac`)
  with integration hardening: safe `explored_order`/`best_cost` defaults in
  the pathfinder base class, walkable-location compatibility helper in the
  Lab/visualizer, defensive Step-slider clamping, and a distinct dotted-amber
  style for congested connections (blocked connections remain dashed red).
- Dedicated tests in `tests/test_algorithm_visualizer.py` covering finder
  instrumentation, Matplotlib drawing, and AppTest UI behaviour.
- Algorithm Lab comparison and visualization runs are documented as
  educational and ephemeral: they are not recorded in Route History or
  Analytics.

### Changed / internal (P2 hygiene)
- Shared `history_storage_label` helper in `components/ui.py` replaces the
  duplicated private helpers in `app.py` and `components/route_history.py`;
  the dead `metric_row` helper was removed. The About page now renders the
  dataset confidence summary.
- Removed the unused `numpy` dependency from `requirements.txt` (nothing in
  the codebase imports NumPy directly) and corrected the README stack table.
- Removed unreferenced `config.py` constants/helpers that implied
  configurability the code never honored (`GRAPH_IS_DIRECTED`,
  `ALGORITHM_NAMES`, `MIN_EDGE_COST`, `HEURISTIC_NAME`,
  `PERSIST_ROUTE_HISTORY`, `MAX_HISTORY_RECORDS`, `env_flag`).

### Added
- Project scaffolding: directory structure, `.gitignore`, `requirements.txt`.
- `config.py` with central paths, constants, and the undirected-graph rule.
- `.streamlit/config.toml` base configuration.
- Documentation skeleton: `README.md`, `ARCHITECTURE.md`, `ALGORITHMS.md`,
  `DEVELOPMENT.md`, `CHANGELOG.md`.
- `LICENSE` — MIT.

### Added (repository)
- Published the repository to GitHub as a **private** repository:
  `https://github.com/eayub006-source/AI-Campus-Pathfinding`.
- Initial commit `8f1cf6b` (scaffolding) and `62b107e` (MIT LICENSE) pushed to
  `main`.

### Added (Milestone 2 — data model & OOP core)
- `core/models.py`: `Location`, `Connection`, `RouteResult`.
- `core/campus_map.py`: `CampusMap` with JSON loading, validation, neighbor /
  cost queries, graph updates, block/unblock, cost changes, and reset.
- `core/pathfinder.py`: `Pathfinder` abstract interface and shared result
  helpers.
- `core/environment.py`: `EnvironmentSimulator` (block, unblock, congestion,
  reset, summaries).
- `data/campus_map.json`: simulated campus dataset (15 locations, 27
  connections, connected, undirected).

### Added (Milestone 3 — algorithms)
- `algorithms/bfs.py`: `BFSPathfinder` (queue, fewest edges).
- `algorithms/dijkstra.py`: `DijkstraPathfinder` (`heapq`, minimum cost).
- `algorithms/astar.py`: `AStarPathfinder` (`f = g + h`, scaled Euclidean `h`).

### Added (Milestone 4 — tests)
- `tests/` with 50 passing tests covering map validation, environment
  simulation, all three algorithms, blocked/unreachable/identical-endpoint
  cases, and Dijkstra/A* consistency.

### Added (Milestone 5 — interactive visualization)
- `visualization/map_view.py`: Plotly campus graph with node labels, blocked
  (dashed red) and congested (orange) styling, start/goal markers, a highlighted
  selected route, per-edge hover details, and a legend.

### Added (Milestone 6 — Streamlit dashboard & Route Planner)
- `app.py`: entry point with session-state initialisation and navigation.
- `components/`: sidebar, overview dashboard, Route Planner, Algorithm Lab, and
  About panels.
- `services/route_service.py`: input validation and routing orchestration.
- `algorithms/__init__.py`: algorithm registry/factory.
- `analysis/route_analyzer.py`: result formatting and summaries.

### Added (Milestone 7 — Environment Simulator)
- `components/environment_simulator.py`: block/unblock, congestion multiplier,
  reset, optional automatic route recalculation, and a before/after route-impact
  comparison.
- Environment changes are stored as serializable session state and the graph is
  rebuilt from the data file on every run, keeping UI, algorithms, and map in
  sync.

### Added (deployment)
- `Dockerfile`, `.python-version`, completed `.streamlit/config.toml`, and a
  README deployment guide (Streamlit Cloud, Docker, any Python host).

### Added (UI testing)
- `tests/test_app_ui.py`: end-to-end Streamlit `AppTest` coverage for
  navigation, route calculation, all algorithms, identical endpoints, swap,
  environment block/reset, and page loads.

### Added (history / analytics workstream)
- `core/route_record.py`: validated, serializable `RouteRecord` with
  shared-interface aliases and `from_result()` adaptation.
- `services/history_store.py`: pluggable storage — SQLite (standard library),
  in-memory, and lazy-import PostgreSQL; database URL resolved from the
  environment / Streamlit secrets (never hardcoded).
- `services/route_history.py`: `RouteHistory` service — record, filter, search,
  detail, CSV/JSON export, clear, dataframe.
- `services/result_adapter.py`: maps `RouteResult` ⇄ the shared result
  interface; `RouteHistory.record_any()` accepts either.
- `analysis/analytics.py`: KPIs and seven chart datasets derived from real
  records.
- `components/route_history.py`: searchable/filterable history table, detail
  view, CSV/JSON export, confirmation-gated clear, empty and error states.
- `components/analytics.py`: KPI cards, seven Plotly charts, algorithm and
  date-range filters, empty states.
- UI/UX refinement: 8-item navigation, Overview quick navigation and recent
  searches, wrapped responsive metric grids, clearer map labels.
- `docs/INTERFACES.md`: agreed shared result contract and coordination rules.
- Tests: `test_route_history.py`, `test_analytics.py`,
  `test_result_adapter.py`, plus AppTest coverage (113 total).

### Changed (campus dataset)
- Replaced the simulated 15-location/27-connection sample dataset with an
  approximate campus dataset: **29 locations, 43 connections**
  (28 walkable + Campus Lake landmark; 39 routable connections). `main` was
  not modified for this work.
- `core/models.py` / `core/campus_map.py`: locations gain `latitude`,
  `longitude`, `confidence`, `source`, `walkable`; connections gain
  `confidence`, `evidence`; maps carry dataset `meta`. Only Campus Lake is
  `verified`; all other positions/paths are explicitly `approximate`.
- Campus Lake is non-walkable: excluded from `neighbors()`/`edge_cost()`,
  rejected as a route endpoint by every pathfinder and by `RouteService`,
  hidden from planner/simulator choices, and drawn as a landmark diamond
  with dotted lakeside edges.
- `tools/build_campus_map.py`: reproducible generator/validator enforcing
  building (30 m) and lake (70 m) clearance, walkable connectivity, and
  A*-admissible costs (≥ straight-line distance). Costs are approximate
  metres (straight-line × detour).
- Visualization/UI: axis titles from dataset `meta` (metres, local tangent
  plane), confidence/source hover text, "approximate layout" notices on
  Overview/Campus Map/Route Planner/Environment Simulator, and a rewritten
  About page. Route Planner, Environment Simulator, Algorithm Lab, Route
  History, and Analytics all work unchanged against the new dataset.
- Tests updated from the old sample IDs/costs to the new campus IDs, plus new
  `tests/test_campus_dataset.py` (counts/provenance, landmark non-routing,
  multi-location Dijkstra=A* agreement, unreachable leaf). Suite: **132 passed**.
- Docs: new `docs/CAMPUS_DATA.md`; README, ARCHITECTURE, DEVELOPMENT,
  ALGORITHMS, and INTERFACES updated for the new schema and confidence model.

### Notes
- Algorithm Comparison and benchmarking remain with the algorithm workstream;
  the shared result interface it will use is already defined in
  `docs/INTERFACES.md`.
- On Streamlit Community Cloud the default SQLite history is not durable across
  redeploys unless a PostgreSQL `DATABASE_URL` is configured.

---

## Milestone log

| Milestone | Summary | Status |
| --- | --- | --- |
| 1 | Repository & scaffolding | Complete |
| 2 | Campus graph data model & OOP core | Complete |
| 3 | BFS, Dijkstra, A* implementations | Complete |
| 4 | Algorithm unit tests & validation | Complete (50 tests) |
| 5 | Interactive campus graph visualization | Complete |
| 6 | Streamlit dashboard & Route Planner | Complete |
| 7 | Environment Simulator | Complete |
| 8 | Algorithm comparison & visualization (algorithm workstream) | Complete (merged via PR #5 / PR #6) |
| 9 | Analytics & Route History | Complete |
| 10 | UI refinement, documentation & final testing | Complete |
| 11 | Approximate campus dataset | Complete (merged via PR #2) |