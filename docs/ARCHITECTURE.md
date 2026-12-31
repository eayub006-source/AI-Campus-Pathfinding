# Architecture

**Project:** AI Campus Pathfinding
**Last updated:** PAF-IAST dataset branch (`feature/paf-iast-campus`)

This document explains the modules, their responsibilities, and how they
interact. The design goal is a strict separation of concerns so the project
can be extended module by module.

---

## 1. Layered design

```
┌──────────────────────────────────────────────────────────────┐
│  Presentation layer                                           │
│  app.py + components/ (Streamlit pages, widgets, navigation)  │
└───────────────────────────┬──────────────────────────────────┘
                            │ calls
┌───────────────────────────▼──────────────────────────────────┐
│  Service layer                                                │
│  services/route_service.py  (orchestration)                   │
│  services/route_history.py  (persistence)                     │
└───────────────────────────┬──────────────────────────────────┘
                            │ uses
┌───────────────────────────▼──────────────────────────────────┐
│  Domain layer                                                 │
│  core/campus_map.py   core/pathfinder.py  core/environment.py │
│  core/models.py                                               │
└───────────────────────────┬──────────────────────────────────┘
                            │ invoked by Pathfinder
┌───────────────────────────▼──────────────────────────────────┐
│  Algorithm layer (UI-free)                                    │
│  algorithms/bfs.py  algorithms/dijkstra.py  algorithms/astar.py│
└───────────────────────────┬──────────────────────────────────┘
                            │ reads
┌───────────────────────────▼──────────────────────────────────┐
│  Data layer                                                   │
│  data/campus_map.json   data/route_history.csv / .json        │
└──────────────────────────────────────────────────────────────┘
```

Supporting modules:

- **`visualization/map_view.py`** — renders the graph with Plotly. Depends only
  on the domain model, never on Streamlit internals.
- **`analysis/route_analyzer.py`** — computes metrics and comparisons from
  result objects.
- **`analysis/analytics.py`** — KPIs and chart datasets built from history.
- **`config.py`** — all paths, constants, and tunable values.

The shared result contract between the algorithm and history/analytics
workstreams is documented in [`docs/INTERFACES.md`](INTERFACES.md).

---

## 2. Module responsibilities

### `core/models.py`
Plain data classes shared across layers:

- `Location` — id, name, category, x, y (local-plane metres), description, latitude/longitude (optional WGS84), `confidence`, `source`, `walkable`.
- `Connection` — source, destination, base cost, current cost, status, `confidence`, `evidence`.
- `RouteResult` — found, path, total cost, edge count, explored nodes,
  execution time, algorithm name.

### `core/route_record.py` — `RouteRecord`
- Persistent, serializable record of one route search.
- Validates its own fields and accepts both canonical and shared-interface
  key names.
- `from_result()` adapts a `RouteResult`; storage- and UI-free.

### `core/campus_map.py` — `CampusMap`
- Loads and validates the campus map from JSON, including dataset `meta`,
  confidence/source/evidence fields, lat/lon ranges, and the `walkable` flag.
- Stores nodes and edges plus dataset metadata (`name`, coordinate units,
  accuracy statement). Map axis titles are derived from `meta`.
- Exposes neighbor and edge-cost queries for **open, walkable** edges only:
  edges incident to a non-walkable landmark (Campus Lake) are excluded, so no
  algorithm can route through or end on it.
- `walkable_location_ids()` / `is_walkable()` support the planner, simulator,
  and dashboard counts.
- Supports blocked connections and graph updates.

### `core/pathfinder.py` — `Pathfinder`
- Abstract base class defining the shared interface: `find_path(start, goal)`.
- Guarantees a consistent `RouteResult` format for every algorithm.

### `core/environment.py` — `EnvironmentSimulator`
- Block / unblock connections.
- Increase simulated costs (congestion).
- Reset the environment.
- Notifies the application so routes can be recalculated.

### `algorithms/`
- `bfs.py` — `BFSPathfinder`
- `dijkstra.py` — `DijkstraPathfinder`
- `astar.py` — `AStarPathfinder`

Each extends `Pathfinder`, is fully independent of the UI, and uses the
`CampusMap` interface only.

### `services/route_service.py` — `RouteService`
- Coordinates map loading, algorithm selection, and route computation.
- Persists route requests/results via `RouteHistory`.
- Exposes a small, stable API used by every UI component.

### `services/history_store.py`
- `HistoryStore` interface with SQLite (standard library), in-memory, and
  PostgreSQL backends.
- The database URL is resolved from the environment / Streamlit secrets; no
  credentials are stored in source.

### `services/route_history.py` — `RouteHistory`
- Records route requests/results, filters and searches them, exports CSV/JSON,
  and clears history.
- `record_any()` accepts either a `RouteResult` or a shared-interface dict.

### `services/result_adapter.py`
- Maps the canonical `RouteResult` shape and the shared result interface onto
  each other, so history/analytics work with either.

### `analysis/route_analyzer.py` — `RouteAnalyzer`
- Computes route cost, edge count, explored-node count, and timing.
- Compares multiple algorithm results on the same scenario.

### `analysis/analytics.py` — `HistoryAnalytics`
- KPIs (totals, averages, most-used algorithm, popular locations) and chart
  datasets derived from stored records. No hardcoded values.

### `visualization/map_view.py`
- Builds the Plotly figure: nodes, edges, labels, blocked styling, congestion
  styling, start/goal markers, route highlight, non-walkable landmark
  styling (Campus Lake diamond + dotted lakeside edges), and confidence/
  source hover text. Axis titles come from dataset `meta`.

### `components/`
Streamlit UI panels, one per navigation section:
`sidebar.py`, `dashboard.py` (Overview), `explore_campus.py`, `route_planner.py`
(Plan a Route, including the search replay), `route_history.py` (Recent Routes),
`environment_simulator.py`, `analytics.py`, and `about.py`. Two modules fill
sections of those pages: `route_intelligence.py` (algorithm comparison, in
Analytics) and `technical_docs.py` (algorithm reference, in About). Shared
helpers are in `ui.py`. `theme.py` holds the one stylesheet; its colours come
from the palette in `config.py`, which `.streamlit/config.toml` must match.

### `app.py`
Thin entry point: builds session state, renders navigation, and dispatches to
the active component. Contains **no** algorithm or graph logic.

---

## 3. Data flow (route request)

1. User picks start, destination, and algorithm in the UI.
2. `RouteService` validates the selection against `CampusMap`.
3. The selected `Pathfinder` runs and returns a `RouteResult`.
4. `RouteAnalyzer` derives summary metrics.
5. `RouteHistory` appends the record to CSV/JSON.
6. The map component re-renders with the route highlighted.

---

## 4. Design principles

- **Algorithms are UI-free** and unit-testable in isolation.
- **Data-driven graph**: editing `campus_map.json` changes the map without code
  changes. Structural dataset changes belong in `tools/build_campus_map.py`
  (see `docs/CAMPUS_DATA.md`).
- **Honest provenance**: unverified positions/paths are marked `approximate`;
  only independently evidenced positions may be `verified`.
- **Single source of truth**: `config.py` owns paths and constants.
- **Consistent result contract** across all algorithms.
- **No hardcoded campus values** in logic modules.

---

## 5. Undirected graph rule

The campus graph is **undirected**. When a connection `{A, B}` is loaded, it is
available as `A → B` **and** `B → A` at the same cost. Blocking it blocks both
directions. This rule is enforced in `CampusMap` and applied consistently by
the algorithms, the simulator, and the visualization.
