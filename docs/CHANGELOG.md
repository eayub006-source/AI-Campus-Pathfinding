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

### Notes
- The Streamlit UI, visualization, comparison, and history are planned for
  Milestones 5–10 and are **not** implemented yet.

---

## Milestone log

| Milestone | Summary | Status |
| --- | --- | --- |
| 1 | Repository & scaffolding | Complete |
| 2 | Campus graph data model & OOP core | Complete |
| 3 | BFS, Dijkstra, A* implementations | Complete |
| 4 | Algorithm unit tests & validation | Complete (50 tests) |
