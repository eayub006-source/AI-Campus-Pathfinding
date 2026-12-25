# AI Campus Pathfinding & Dynamic Route Optimizer

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![Framework](https://img.shields.io/badge/UI-Streamlit-FF4B4B.svg)](https://streamlit.io/)
[![Tests](https://img.shields.io/badge/tests-pytest-green.svg)](https://docs.pytest.org/)
[![License](https://img.shields.io/badge/license-MIT-lightgrey.svg)](LICENSE)

An interactive web application that models a university campus as a **weighted
graph** and finds, visualizes, and compares routes using **BFS**, **Dijkstra's
algorithm**, and **A\* search**. Users can simulate blocked corridors and
congestion, then watch the recommended route change in real time.

> **Academic project.** Course: **COMP-212L — Programming for AI Lab**
> Institution: **Pak-Austria Fachhochschule: Institute of Applied Sciences and
> Technology**, School of Computing Sciences.

---

## ⚠️ Simulation disclaimer

This application uses a **simulated** campus environment. It does **not**
provide real GPS positioning, live pedestrian tracking, real-time campus
traffic, or officially surveyed navigation data. All locations, connections,
and travel costs are illustrative and editable by the project team.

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

1. Model a small campus as a graph with named locations and walkable
   connections stored in a structured data file.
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
  distinguishable.
- **Route Planner** with start/destination/algorithm selection and a full
  results panel (route, cost, edges, explored nodes, execution time).
- **Algorithm Lab** — an educational view explaining how each algorithm
  explores the graph, with pseudocode and complexity notes for the viva.
- **Environment Simulator** — block/unblock connections, apply congestion,
  reset the environment, and recompute an existing route.
- **Algorithm Comparison** — run all three algorithms on the same scenario and
  view a side-by-side metrics table and charts.
- **Analytics & History** — route-search history persisted to CSV/JSON with
  export controls.
- **Robust validation** — invalid locations, duplicate IDs, missing endpoints,
  negative costs, malformed JSON, unreachable destinations, and identical
  start/destination are all handled without crashing.

---

## Technology stack

| Layer | Technology |
| --- | --- |
| Language | Python 3.10+ |
| Web interface | Streamlit |
| Numerical / data | NumPy, Pandas |
| Visualization | Matplotlib, Plotly |
| Algorithms | Custom Python implementations using `heapq` |
| Persistence | JSON, CSV |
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
  `EnvironmentSimulator`, and data classes.
- **`algorithms/`** — independent, UI-free implementations of BFS, Dijkstra,
  and A\*.
- **`services/`** — orchestration (`route_service`) and persistence
  (`RouteHistory`).
- **`analysis/`** — `RouteAnalyzer` for metrics and algorithm comparison.
- **`visualization/`** — Plotly rendering of the campus graph.
- **`components/`** — Streamlit UI panels (sidebar, dashboard, planner, etc.).
- **`data/`** — editable campus map and persisted route history.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for module responsibilities
and interaction details.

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
│   └── models.py
│
├── data/
│   ├── campus_map.json
│   └── route_history.csv
│
├── visualization/
│   ├── __init__.py
│   └── map_view.py
│
├── analysis/
│   ├── __init__.py
│   └── route_analyzer.py
│
├── services/
│   ├── __init__.py
│   └── route_service.py
│
├── components/
│   ├── __init__.py
│   ├── sidebar.py
│   ├── dashboard.py
│   ├── route_planner.py
│   ├── algorithm_comparison.py
│   └── analytics.py
│
├── tests/
│   ├── __init__.py
│   ├── test_bfs.py
│   ├── test_dijkstra.py
│   ├── test_astar.py
│   ├── test_campus_map.py
│   └── test_environment.py
│
├── docs/
│   ├── ARCHITECTURE.md
│   ├── ALGORITHMS.md
│   ├── DEVELOPMENT.md
│   └── CHANGELOG.md
│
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

To include coverage:

```bash
pip install pytest-cov
pytest -v --cov=algorithms --cov=core
```

---

## Deployment

The application is a standard Streamlit app and needs no external services.

### Option A — Streamlit Community Cloud (simplest)

1. Push the repository to GitHub (public or private).
2. Go to **https://streamlit.io/cloud** → **New app**.
3. Select the repository, branch `main`, and main file `app.py`.
4. Deploy. Streamlit Cloud installs `requirements.txt` automatically and runs
   `streamlit run app.py`.

### Option B — Docker

```bash
docker build -t campus-pathfinding .
docker run --rm -p 8501:8501 campus-pathfinding
```

Then open `http://localhost:8501`.

### Option C — Any Python host (Render, Railway, Fly, a VPS)

- **Build/run command:** `streamlit run app.py --server.port=$PORT --server.address=0.0.0.0`
- **Environment:** Python 3.10+ (`.python-version` pins 3.11)
- **Dependencies:** `pip install -r requirements.txt`

### Configuration files

| File | Purpose |
| --- | --- |
| `requirements.txt` | Python dependencies |
| `.streamlit/config.toml` | Streamlit server/theme settings |
| `.python-version` | Recommended Python version |
| `Dockerfile` | Container image |
| `config.py` | Application paths, constants, and the undirected-graph rule |

---

## Modifying the campus data

The campus is **data-driven**. To add, remove, rename, or modify locations and
connections, edit **`data/campus_map.json`** — no algorithm code needs to
change.

The shipped dataset contains **15 locations** and **27 connections** and is
fully connected. Edge costs are derived from the straight-line distance between
coordinates, which keeps the A\* heuristic admissible.

Each location has a unique `id`, a `name`, a `category`, `x`/`y` coordinates,
and an optional `description`. Each connection has a `source`, `destination`,
`base_cost`, and `status` (`open` or `blocked`).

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
| 8 | Algorithm Comparison | Planned |
| 9 | Analytics & Route History | Planned |
| 10 | UI refinement, documentation & final testing | Planned |

---

## Known limitations

- Simulated map only — no real GPS, live traffic, or surveyed data.
- Congestion is a configurable cost multiplier, not a live sensor feed.
- Execution times are small and noisy; they are measured and reported but not
  treated as rigorous benchmarks.
- Single-user, local, file-based history (no database or authentication).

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
| Eshal Ayub | B25F1061AI100 | BS AI | Core algorithm design & search logic; BFS/Dijkstra/A\* implementation; route correctness; viva explanation. |
| Momna Khalid | B25F1181AI106 | BS AI | Data preparation, campus graph & testing; Pandas/NumPy validation; dynamic blockage/congestion; test scenarios. |
| Third member | TBC | BS AI | Backend / interface integration & visualization (Streamlit), route visualization, integration testing. |

> Role splits identify primary ownership, not permission to work in isolation.
> All members review each other's code and share understanding of the system.

---

## License

This project is released under the **MIT License** — see [`LICENSE`](LICENSE).
The repository is intended to be **private** for academic use.
