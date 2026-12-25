# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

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

### Notes
- Algorithm Comparison and Analytics & Route History (Milestones 8–9) and
  final UI refinement (Milestone 10) are planned and **not** yet implemented.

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
| 8–10 | Comparison, analytics/history, refinement | Planned |
