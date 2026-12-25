# Architecture

**Project:** AI Campus Pathfinding & Dynamic Route Optimizer
**Last updated:** Milestone 7 (MVP)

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
- **`config.py`** — all paths, constants, and tunable values.

---

## 2. Module responsibilities

### `core/models.py`
Plain data classes shared across layers:

- `Location` — id, name, category, x, y, description.
- `Connection` — source, destination, base cost, current cost, status.
- `RouteResult` — found, path, total cost, edge count, explored nodes,
  execution time, algorithm name.

### `core/campus_map.py` — `CampusMap`
- Loads and validates the campus map from JSON.
- Stores nodes and edges.
- Exposes neighbor and edge-cost queries.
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

### `services/route_history.py` — `RouteHistory`
- Appends route records to CSV and JSON.
- Loads prior history for the Analytics view.

### `analysis/route_analyzer.py` — `RouteAnalyzer`
- Computes route cost, edge count, explored-node count, and timing.
- Compares multiple algorithm results on the same scenario.

### `visualization/map_view.py`
- Builds the Plotly figure: nodes, edges, labels, blocked styling, congestion
  styling, start/goal markers, and route highlight.

### `components/`
Streamlit UI panels, one per navigation section:
`sidebar.py`, `dashboard.py`, `route_planner.py`, `algorithm_comparison.py`,
`analytics.py`, plus Algorithm Lab, Environment Simulator, and About panels.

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
  changes.
- **Single source of truth**: `config.py` owns paths and constants.
- **Consistent result contract** across all algorithms.
- **No hardcoded campus values** in logic modules.

---

## 5. Undirected graph rule

The campus graph is **undirected**. When a connection `{A, B}` is loaded, it is
available as `A → B` **and** `B → A` at the same cost. Blocking it blocks both
directions. This rule is enforced in `CampusMap` and applied consistently by
the algorithms, the simulator, and the visualization.
