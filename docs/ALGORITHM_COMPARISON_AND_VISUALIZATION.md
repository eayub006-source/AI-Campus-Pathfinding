# Algorithm Comparison and Visualization

This document describes the Algorithm Comparison and Visualization features
of AI Campus Pathfinding **as implemented on the current `main` branch**:
the comparison engine (`analysis/comparison.py`), the three pathfinders
(`algorithms/`), the step-by-step visualizer
(`components/algorithm_visualizer.py`), Route Intelligence in Analytics
(`components/route_intelligence.py`), and the technical reference in
About & Documentation (`components/technical_docs.py`).

It is complementary to [ALGORITHMS.md](ALGORITHMS.md), which covers the
algorithms themselves (shared result contract, per-algorithm detail, fair
comparison rules). This document focuses on how the algorithms are
**compared** and **visualized**, how timing is measured, and how a developer
or reviewer can reproduce the experiment. Layering and shared interfaces
are documented in [ARCHITECTURE.md](ARCHITECTURE.md) and
[INTERFACES.md](INTERFACES.md).

---

## A. Overview

AI Campus Pathfinding models the PAF-IAST campus as a weighted, undirected
graph (29 locations, 43 connections in `data/campus_map.json`). Three
search algorithms are implemented as interchangeable finders behind one
shared interface (`core/pathfinder.py::Pathfinder`, returning
`core/models.RouteResult`):

| Algorithm | Class | Optimizes |
| --- | --- | --- |
| BFS | `algorithms.bfs.BFSPathfinder` | Fewest edges (unweighted) |
| Dijkstra | `algorithms.dijkstra.DijkstraPathfinder` | Minimum total weighted cost |
| A* | `algorithms.astar.AStarPathfinder` | Minimum total weighted cost, heuristic-guided |

The interface exposes these finders in three places:

1. **Analytics → Route Intelligence** — all three algorithms run side-by-side on the same
   scenario and their cost, path length, explored-node count and execution
   time are tabulated (`ComparisonEngine`).
2. **About & Documentation → Step-by-step walkthrough** — one algorithm's search is replayed step by step on
   the campus graph, showing which nodes it expands, in which order, and
   (for Dijkstra/A*) the accumulated cost `g(n)` / `f(n) = g(n) + h(n)` at
   each step (the Matplotlib visualizer in `components/algorithm_visualizer.py`).

3. **Plan a Route → How it was found** — the planned route's search is
   replayed on the Plotly campus map (`_render_search_replay` in
   `components/route_planner.py`).

All three are **educational and ephemeral by design**: they call
`ComparisonEngine` / `create_pathfinder` directly and are intentionally
*not* recorded in Recent Routes or the history charts (which record planned
routes made through `services/route_service.py`). The in-app captions state
this explicitly.

Campus Lake (`campus_lake`) is a non-walkable landmark in the dataset: it
is drawn on maps for orientation but excluded from routing, from the
visualizer's nodes/edges, and from every endpoint selector (see §G).

---

## B. Algorithm Comparison Engine

Source: `analysis/comparison.py` — class `ComparisonEngine`, method
`run(start, goal, repeats=5) -> pandas.DataFrame`.

### B.1 How algorithms are compared

For one scenario (`start`, `goal`) the engine:

1. Validates both endpoints once: unknown ids raise
   `ValueError("Unknown location: …")`; non-walkable ids (e.g. the lake)
   raise `ValueError("Location is not walkable: …")`. `repeats < 1`
   raises `ValueError("repeats must be at least 1")`.
2. Iterates `available_algorithms()` — the order of `ALGORITHM_REGISTRY`
   in `algorithms/__init__.py`, currently `["BFS", "Dijkstra", "A*"]` —
   creating a **fresh finder instance per algorithm** via
   `create_pathfinder(name, campus_map)`.
3. For each finder: performs the warm-up run(s), then `repeats` timed
   runs (§F), keeping the last `RouteResult` for the route metrics.
4. Appends one row per algorithm and returns them as a `DataFrame` with
   exactly these columns, in this order:

| Column | Meaning |
| --- | --- |
| `Algorithm` | `BFS`, `Dijkstra`, or `A*` |
| `Found` | Whether a route was found |
| `Path cost` | Total weighted cost of the returned path (`round(…, 2)`), or `None` if not found |
| `Path length` | Number of edges in the returned path (`edge_count`), or `None` if not found |
| `Explored nodes` | Nodes expanded during the search (see §C for the exact counting rule per finder) |
| `Median time (ms)` | **Primary timing metric** — median of the timed repeats (§F) |
| `Avg time (ms)` | Mean of the timed repeats, retained for continuity with earlier reports |

`None` (rendered as a missing value) is used for cost/length when no route
exists so that "no route" is never confused with a zero-cost route; this
applies to unreachable destinations, including the case where every
starting connection is blocked.

### B.2 Identical conditions for every algorithm

Fairness is structural, not conventional:

- **Same map object:** all finders wrap the same `CampusMap` instance
  passed to `ComparisonEngine`. Blocked connections and congestion are
  stored in that map (`Connection.status` / `Connection.current_cost`),
  so every algorithm sees exactly the same environment.
- **Same graph query:** finders only ever traverse
  `CampusMap.neighbors(node)`, which returns `(neighbor_id, current_cost)`
  for **open, walkable** edges only, **sorted** by `(neighbor_id, cost)`.
  Blocked edges are excluded by the query itself, congested edges are
  seen at their raised current cost, lakeside edges incident to a
  non-walkable landmark are excluded, and sort order makes tie-breaking
  deterministic.
- **Same endpoints:** the validated `start`/`goal` arguments are passed
  unchanged to every finder.
- **No mutation:** searching does not modify the graph; a dedicated test
  (`test_comparison_does_not_mutate_graph`) asserts edge costs are
  unchanged after a comparison run.
- **Deterministic route results:** route metrics (found/cost/length/
  explored) are identical for any `repeats` value; only the timing columns
  change (`test_repeats_do_not_change_route_results`).

### B.3 Metrics in detail

- **Path cost** is the sum of the *current* costs of the edges on the
  returned path. For Dijkstra/A* it is the optimum under the current
  environment; for BFS it is the weighted sum along BFS's fewest-edges
  path (BFS itself ignores weights while searching — §C.1).
- **Path length** is `edge_count = len(path) - 1`; identical
  start/destination yields path `[start]`, cost `0.0`, length `0`.
- **Explored nodes** counts nodes *expanded* (removed from the frontier
  and processed), including the goal when reached, and `0` when
  start == goal. It is a property of the search strategy, not of the
  machine.
- **Execution time** is each finder's own `execution_time_ms`, measured
  with `time.perf_counter()` around the search loop inside `find_path`
  (see §F.3 for exactly what is inside/outside that window).

---

### B.4 Heuristic comparison

`ComparisonEngine.heuristic_comparison(start, goal, repeats=5)` extends the
experiment to A* heuristic choices on the same scenario and timing
methodology: Dijkstra baseline, A* with Euclidean (scale 1.0), zero,
Manhattan, and scaled-Euclidean (×1.5) heuristics. Rows add `Heuristic` and
`Optimal guarantee` columns, which state honestly per configuration whether
minimum cost is guaranteed (Euclidean scale 1.0 and zero yes; Manhattan and
scaled > 1 **no** — see §C.3). Route Intelligence renders this table for the
live-comparison endpoints (§E).

---

## C. Algorithm Characteristics

All three finders share the `Pathfinder` contract: validate endpoints
(`_validate_endpoints` raises `CampusMapError` for unknown or
non-walkable endpoints), reset visualization instrumentation
(`explored_order`, `best_cost`) at the start of every `find_path` call,
and return a `RouteResult` via `_make_result`. Instrumentation is safe to
read before the first search (empty list/dict) — `core/pathfinder.py`.

### C.1 BFS — `algorithms/bfs.py::BFSPathfinder`

- **Principle:** FIFO queue; expands nodes level by level (all 1-edge
  neighbours, then all 2-edge, …). Neighbours are marked visited when
  *enqueued*; the goal test happens when a node is *dequeued*.
- **Weights:** ignored during the search (`_cost` is discarded). It
  therefore returns the path with the **fewest edges**, which is *not*
  necessarily the lowest weighted cost. The reported `Path cost` is
  computed afterwards by summing current edge costs along that path
  (`Pathfinder._path_cost`) — it is a measurement of the chosen path,
  not BFS's objective.
- **Optimality:** optimal for edge count on an unweighted graph. Not
  optimal — and not intended to be — for weighted route cost.
- **Complexity (theoretical):** time O(V + E), space O(V).
- **Implementation notes:** `best_cost` stays `{}` for BFS (there is no
  `g(n)`); the visualizer therefore does not show a cost for BFS
  steps. Message on success: *"Found the route with the fewest edges
  (unweighted)."*

### C.2 Dijkstra — `algorithms/dijkstra.py::DijkstraPathfinder`

- **Principle:** min-heap (`heapq`) keyed by accumulated cost `g(n)`;
  repeatedly expands the cheapest discovered node. Heap entries are
  `(g, counter, node)` where the insertion `counter` is a tie-breaker so
  node ids are never compared. Stale heap entries are skipped via a
  `visited` (closed) set on pop; neighbours already visited are not
  relaxed.
- **Weights:** full current edge costs. Requires non-negative weights —
  enforced when the map is loaded/validated (`core/campus_map.py`
  rejects negative costs), not re-checked per search.
- **Optimality:** minimum total (weighted) cost, given non-negative
  weights. Blocked edges are excluded by `neighbors()`, so rerouting
  around them is automatic.
- **Complexity (theoretical):** time O((V + E) log V), auxiliary space O(V + E). The lazy heap may contain duplicate entries after successful relaxations.
- **Implementation notes:** `best_cost` is aliased to the `dist` dict
  (`node -> g(n)`), which the visualizer reads for its per-step `g(n)`
  readout. Explored count = nodes closed, goal included.

### C.3 A* — `algorithms/astar.py::AStarPathfinder`

- **Principle:** like Dijkstra, but the heap is keyed by
  `f(n) = g(n) + h(n)` with `h(n) = heuristic_scale × euclidean_distance(n, goal)`
  (`Pathfinder._euclidean` over the dataset coordinates). Entries are
  `(f, counter, node)`; closed nodes are never re-opened.
- **Weights:** full current edge costs, non-negative required (same
  validation as Dijkstra).
- **Optimality:** minimum total cost when `h` is consistent and edge
  weights are non-negative. The implementation uses a closed set and
  never re-opens expanded nodes, so consistency is the required
  guarantee for this graph-search implementation. The shipped
  configuration uses `config.HEURISTIC_SCALE = 1.0`; with this dataset
  every edge cost is at least the straight-line distance between its
  endpoints. By the Euclidean triangle inequality, the scaled-Euclidean
  heuristic is therefore consistent and A* returns the same minimum
  cost as Dijkstra (typically exploring fewer nodes). The
  `heuristic_is_admissible` property checks only whether
  `heuristic_scale <= 1.0`; it does not validate the dataset's edge
  costs. If a caller uses a scale above 1.0 or a dataset contains an
  edge cheaper than its straight-line distance, the optimality
  guarantee no longer holds. No UI control exposes the scale; the app
  and comparison engine always use the default.
- **Complexity (theoretical):** time O((V + E) log V), auxiliary
  space O(V + E) — the lazy heap can contain duplicate entries after
  successful relaxations. Actual expansions depend on heuristic quality
  (§F distinguishes this from measured milliseconds).
- **Implementation notes:** `best_cost` is aliased to `g_score`; the
  visualizer displays `f = g + h` for the current node by calling
  `finder.heuristic(current, goal)` directly.

### C.4 Side-by-side summary

| Property | BFS | Dijkstra | A* |
| --- | --- | --- | --- |
| Frontier | FIFO queue | Min-heap on `g(n)` | Min-heap on `f(n)=g(n)+h(n)` |
| Uses edge weights? | No (search); reported cost is summed afterwards | Yes | Yes |
| Objective | Fewest edges | Minimum total cost | Minimum total cost |
| Optimal? | For edge count only | Yes (non-negative weights) | Yes with a consistent heuristic and non-negative weights (current dataset/configuration) |
| Heuristic | None | None | Euclidean distance × scale |
| Time (theoretical) | O(V + E) | O((V + E) log V) | O((V + E) log V) |
| Auxiliary space (theoretical) | O(V) | O(V + E) | O(V + E) |
| `best_cost` for visualizer | Always `{}` | `dist` (`g(n)`) | `g_score` (`g(n)`) |

Worked dataset example (deterministic route metrics, pinned by tests):
Business Incubation Center → Boys Hostel — BFS takes **6 edges / 1532.8**
while Dijkstra and A* take **7 edges / 1516.3**: BFS is edge-optimal but
weighted-cost-suboptimal. Conversely, Main Gate → FITP happens to give
all three algorithms 6 edges / 1189.3, differing only in explored nodes
(BFS 26, Dijkstra 28, A* 16 on the current dataset).

---

## D. Algorithm Visualization

Source: `components/algorithm_visualizer.py` — `draw_graph(...)` (drawing)
and `render_visualizer(campus_map)` (Streamlit page section). This is the
Matplotlib step-through used in the documentation page's **Step-by-step
walkthrough** tab. (The interactive Plotly campus map used by the other
pages is a separate renderer, `visualization/map_view.py::build_campus_figure`.
Its `explored` and `current` arguments draw the replay in Plan a Route.)

### D.1 How a step is represented

`render_visualizer` runs the selected finder **once, in full**, then
replays its recorded instrumentation:

- `finder.explored_order` — node ids in expansion order (goal last when
  found; partial order when unreachable).
- `finder.best_cost` — `g(n)` per discovered node for Dijkstra/A*
  (`{}` for BFS).

The slider position `step` (1-based) selects a prefix of that order:
`explored = set(order[:step])`, `current = order[step - 1]`. Nothing is
re-searched while sliding; the visualizer is a replay of a completed,
recorded search, so step rendering itself performs no pathfinding.

Each frame (`draw_graph`, figure size 10×7, equal aspect, axes off):

| Element | Rendering |
| --- | --- |
| Open connection | Solid lightgray line |
| Blocked connection | Dashed red line (`#DC2626`, `--`) |
| Congested connection (`current_cost > base_cost`) | Dotted amber line (`#D97706`, `:`) |
| Unexplored node | Lightgray filled marker |
| Explored node | Orange marker |
| Current node | Deepskyblue marker (takes precedence over explored) |
| Final path (only on the last step, when found) | Solid green line, width 3, over the route edges |
| Node labels | Numbers (1…N in `walkable_location_ids()` order) centred on markers, fontsize 8. (Human-readable names appear in the selectors/step text as `"<number>. <name>"`, rather than as drawn map text, so long names never overlap.) |

Edges incident to Campus Lake are never drawn in the visualizer (the
loop skips any edge whose endpoints are not both walkable), and the lake
is never numbered or selectable: endpoint dropdowns are built from
`components/ui.walkable_location_ids(campus_map)`, the shared
compatibility helper also used by the dashboard, planner, documentation and app
startup.

Below the figure, the page prints `Step k of N: exploring <node>` plus an
algorithm-specific line: a level-order explanation for BFS, the current
`g(n)` for Dijkstra, and `f(n) = g(n) + h(n)` (computed live via
`finder.heuristic(current, goal)`) for A*. On the final step it either
lists the route (`Route: A → B → …`) or warns that no route exists.

### D.2 Step slider behaviour

- Rendered only when the search explored more than one node; range
  `1..len(explored_order)`, default `1`, widget key
  `f"vis_step_{name}_{start}_{goal}"`. Because the key embeds algorithm,
  start and goal, choosing a different search creates a fresh slider at
  step 1.
- **Environment changes:** the app rebuilds the `CampusMap` from session
  state on every rerun, and the visualizer re-runs the finder on that
  fresh map — so blocked/congested styling and the search order always
  reflect the current environment. If the order shrinks under the stored
  slider position, the step is **clamped** into range
  (`min(max(step, 1), total)`) instead of erroring; the slider position
  itself is retained (it is *not* reset) when only the environment/order
  changes for the same algorithm/start/goal.
- Identical start/destination short-circuits before searching (info
  message, no slider); an empty recorded order (defensive case) shows a
  warning. Both cases are covered by AppTest tests.
- **Compact labels:** when the sidebar *Compact map labels* toggle
  (`st.session_state["compact_map_labels"]`, `components/sidebar.py`)
  is on, `draw_graph(compact_labels=True)` still draws every marker but
  only prints numbers for explored/current/final-path nodes. Default is
  off (full numbering, as in §D.1).

---

## E. Where it appears in the app

**Technical reference** (`components/technical_docs.py::render_technical_docs`,
in About & Documentation, Pathfinding Algorithms):

| Tab | Content |
| --- | --- |
| BFS / Dijkstra / A* | Summary, **Optimality**, and notes from `EXPLANATIONS[name]`, with `PSEUDOCODE[name]` in an expander. A table above the tabs lists objective, weights, and complexity |
| Step-by-step walkthrough | `render_visualizer(campus_map)` (§D) |

The worked dataset example (§C.4) and a heuristic-optimality note follow.

### E.1 Live comparison

`render_route_comparison(campus_map)` in `components/route_intelligence.py`
offers Start/Destination selectboxes (walkable locations only, defaulting to
the planner's current choice), then calls
`ComparisonEngine(campus_map).run(start, goal)` with the default
`repeats=5` and shows one card per algorithm, with the
resulting table in an expander. If any algorithm reports
`Found == False` it warns *"No route: the connections needed are blocked."*
The caption under the table documents the timing methodology (warm-up +
5 timed repeats, median primary) and that comparisons are not saved.

### E.2 Pseudocode fidelity

The pseudocode blocks teach the textbook algorithms and match the
implementations in structure (early exit when start == goal; goal test
on expansion/pop; parent-pointer reconstruction; *"no path"* fallthrough).
Two deliberate simplifications differ from the code and do not affect
optimality:

- Dijkstra pseudocode pushes `(cost, node)` heap pairs; the code pushes
  `(cost, counter, node)` so equal-cost ties never compare node ids.
- A* pseudocode pushes `(f, tentative_g, node)`; the code pushes
  `(f, counter, node)`. Among equal-`f` entries the two can expand nodes
  in different orders and return a different equal-cost path, but the
  returned cost is the same minimum (for a consistent `h` with this
  closed-set implementation).

BFS pseudocode matches `BFSPathfinder` exactly (visited-at-enqueue,
goal-on-dequeue). BFS complexity text in the app — O(V + E) time, O(V) auxiliary
space — and the Dijkstra/A* O((V + E) log V) time, O(V + E) auxiliary
space figures are the theoretical bounds also listed in
`docs/ALGORITHMS.md`; the latter account for lazy priority queues that
may hold duplicate entries. These bounds describe growth, not the
millisecond values measured in §F.

### E.3 Interaction with map and environment

These sections receive the same per-rerun rebuilt `CampusMap` as every other
page, so simulator changes (blocked/congested edges) are immediately
visible to the live comparison and visualizer, and edge styling in the
visualizer reflects the current environment (§D.2). These runs bypass
`RouteService` entirely: nothing is written to route history,
and the page says so.

---

## F. Benchmarking Methodology

This section is sufficient to reproduce the comparison experiment.

### F.1 Test setup

- **Graph:** `CampusMap.from_json(config.CAMPUS_MAP_PATH)` — the shipped
  PAF-IAST dataset (29 locations, 43 connections; 28 walkable locations
  participate in routing). Use a *freshly loaded* map per experiment
  session if you mutate it (e.g. with `EnvironmentSimulator`), so runs
  are comparable.
- **Scenario:** one `(start, goal)` pair; all algorithms receive the
  identical pair and the identical map/environment (§B.2).
- **Code path:** `ComparisonEngine(map).run(start, goal, repeats=N)`
  (default `N = 5`), or equivalently the app's live comparison
  (which uses the default).

Minimal reproducible snippet:

```python
import config
from core.campus_map import CampusMap
from analysis.comparison import ComparisonEngine

campus_map = CampusMap.from_json(config.CAMPUS_MAP_PATH)
table = ComparisonEngine(campus_map).run("main_gate", "technology_park_fitp", repeats=5)
print(table.to_string(index=False))
```

Route metrics in the output (cost, length, explored) are deterministic
for a given dataset/environment; timing columns vary between runs and
machines — see §F.4.

### F.2 Warm-up and repetitions

Per algorithm, in registry order (BFS, then Dijkstra, then A*):

1. `ComparisonEngine.WARMUP_RUNS` (= 1) untimed `find_path` run(s) with
   the same inputs; results discarded. Purpose: exercise interpreter
   caches/code paths so timed repeats are not cold starts.
2. `repeats` timed runs (default 5). Each timed run creates **no** new
   finder — the same finder instance is reused, and every `find_path`
   call resets its own instrumentation, so repeats are independent
   searches.

### F.3 Timing measurement

`execution_time_ms` is measured **inside** each finder's `find_path`
with `time.perf_counter()`:

- Window starts after endpoint validation and instrumentation reset,
  and ends when the search loop finishes — i.e. it covers the frontier
  search itself (heap/queue operations and `neighbors()` queries).
- It excludes: endpoint validation, path reconstruction
  (`_reconstruct`), result-object creation, warm-up runs, `DataFrame`
  assembly, Streamlit rendering, and all visualization (`draw_graph` is
  never called by the comparison engine). Visualization overhead is
  therefore excluded by construction, not by subtraction.

Aggregation (`statistics.median` / `statistics.fmean`, both rounded to
3 decimals for reporting):

- **`Median time (ms)` — primary.** With repeats=5 it is the middle
  value; robust to a single scheduling outlier.
- **`Avg time (ms)`** — arithmetic mean, retained so existing reports
  and tests that read the average keep working.

The methodology itself is unit-tested with a fake finder returning
canned times (`tests/test_comparison.py`:
`test_warmup_run_is_excluded_and_median_is_primary`,
`test_median_with_even_repeats_and_tiny_times`,
`test_single_repeat_median_is_the_timed_value`), so warm-up exclusion
and median arithmetic are verified deterministically, without relying
on wall-clock values.

### F.4 Interpretation and limitations of the numbers

- The campus graph is tiny (28 routable nodes); absolute times are
  sub-millisecond-scale and dominated by interpreter overhead and timer
  noise. Treat differences as **indicative**, especially between
  Dijkstra and A* on a single scenario. Do not quote a timing column as
  proof that one algorithm is universally fastest — theoretical
  complexity (§C.4), explored-node counts, and behaviour across many
  scenarios/datasets are the sounder comparisons.
- Algorithms are measured **sequentially** (all repeats of BFS, then
  Dijkstra, then A*) rather than interleaved/randomised; machine load
  drift during a run can therefore bias later algorithms slightly. The
  warm-up run mitigates cold-start effects only.
- Results depend on Python version, CPU, background load, and Streamlit
  rerun timing. Re-running the same command legitimately produces
  different timing columns (route columns stay identical).
- Memory consumption is **not measured** anywhere in the comparison
  (no `tracemalloc`/`resource` instrumentation exists); space figures
  in §C are theoretical bounds only.

---

## G. Limitations and Important Considerations

- **BFS and weighted costs:** BFS minimizes edge count, not metres.
  Its reported `Path cost` can exceed the Dijkstra/A* optimum
  (§C.4 example: 1532.8 vs 1516.3 on the same endpoints). Any statement
  of the form "BFS found the best route" is only correct in the
  unweighted (fewest-edges) sense.
- **Approximate campus data:** building positions and path costs are
  inferred, not surveyed (see `docs/CAMPUS_DATA.md`); only Campus Lake's
  position is `verified`. Costs are approximate metres in a local
  tangent-plane coordinate system (axis titles in the Plotly map say
  so). Conclusions about *relative* algorithm behaviour transfer;
  conclusions about real walking distances do not.
- **A* heuristic guarantee is conditional:** with this implementation's
  no-reopen closed set, optimality requires a consistent heuristic. For
  the shipped dataset, `heuristic_scale <= 1.0` and every edge cost is
  at least the straight-line distance between its endpoints, so the
  scaled-Euclidean heuristic is consistent. A modified dataset with
  shortcut edges cheaper than Euclidean distance, or a scale above
  `1.0`, voids this guarantee. The code's
  `heuristic_is_admissible` property checks only the heuristic scale;
  it does not validate edge costs.
- **Closed-set handling:** Dijkstra/A* never re-open a closed node.
  This is correct for non-negative weights (Dijkstra) and for A* with a
  *consistent* heuristic; the scaled-Euclidean heuristic at scale ≤ 1.0
  on this dataset satisfies the needed conditions.
- **Timing variability:** §F.4. Median-of-5 reduces, but does not
  eliminate, noise on graphs this small.
- **Visualizer specifics:** the full search is computed before the
  first frame (slider replays recorded order); the graph image is a
  static Matplotlib rendering (`st.pyplot`), unlike the interactive
  Plotly maps elsewhere; and on `main` the slider step is clamped —
  not reset — when an environment change alters the order for the
  same algorithm/start/goal (§D.2).
- **Ephemeral runs:** comparison/visualization runs are not recorded
  in Recent Routes or the history charts and their timings are not persisted;
  reproducible benchmark records must be captured by the user (§F.1).
- **Scale:** the implementation targets a campus-scale graph
  (tens of nodes). Neighbour lists are sorted on every query for
  determinism; no attempt is made to optimise for very large graphs.

---

## H. Technical Reference

### H.1 Source map

| File | Key symbols | Responsibility |
| --- | --- | --- |
| `analysis/comparison.py` | `ComparisonEngine.run`, `WARMUP_RUNS` | Fair side-by-side runs; warm-up + repeats; median (primary) and mean timing columns |
| `algorithms/__init__.py` | `ALGORITHM_REGISTRY`, `available_algorithms`, `create_pathfinder` | Name → finder-class registry; the single extension point for new algorithms |
| `algorithms/bfs.py` | `BFSPathfinder.find_path` | FIFO level-order search; fewest edges |
| `algorithms/dijkstra.py` | `DijkstraPathfinder.find_path` | Heap on `g(n)`; minimum weighted cost |
| `algorithms/astar.py` | `AStarPathfinder.find_path`, `.heuristic`, `.heuristic_is_admissible` | Heap on `f(n)=g(n)+h(n)`; scaled-Euclidean `h` |
| `core/pathfinder.py` | `Pathfinder._validate_endpoints`, `._make_result`, `._reconstruct`, `._path_cost`, `._euclidean`; `explored_order`, `best_cost` | Shared contract + visualization instrumentation |
| `core/models.py` | `RouteResult`, `Location`, `Connection` | Shared result/data structures |
| `core/campus_map.py` | `neighbors`, `is_blocked`, `edge_cost`, `walkable_location_ids`, `is_walkable` | Undirected graph; open/walkable sorted adjacency; endpoint & landmark rules |
| `components/algorithm_visualizer.py` | `draw_graph`, `render_visualizer` | Matplotlib step replay; slider; faithful blocked/congested styling |
| `components/technical_docs.py` | `render_technical_docs`, `EXPLANATIONS`, `PSEUDOCODE` | Technical reference and teaching content |
| `components/route_intelligence.py` | `render_route_comparison` | Live comparison and heuristic experiments |
| `components/route_planner.py` | `_render_search_replay` | Search replay on the Plotly campus map |
| `components/ui.py` | `walkable_location_ids`, `render_map` | Compatibility helper for walkable ids; Plotly map rendering (compact-label toggle via session state) |
| `components/sidebar.py` | `compact_map_labels` checkbox | User-selected compact map labels; consumed by Plotly map and visualizer |
| `visualization/map_view.py` | `build_campus_figure` | Interactive Plotly campus map (not the step replay; honours the same compact-label toggle) |
| `config.py` | `HEURISTIC_SCALE`, `CONGESTION_MULTIPLIER` | Tunable defaults used by A* and the environment simulator |

### H.2 Relevant tests

| File | Covers |
| --- | --- |
| `tests/test_comparison.py` | Engine contract/columns; BFS-edge vs weighted-cost optima; blocked/congested behaviour (incl. path-level absence); lake/unknown endpoints; unreachable & identical endpoints; no-mutation; repeats-invariance; warm-up exclusion and median arithmetic with a fake finder |
| `tests/test_algorithm_visualizer.py` | Instrumentation (`explored_order`/`best_cost` invariants, reset, real-map totals); `draw_graph` structure/styles/colours/compact numbering; AppTest rendering per algorithm, slider behaviour incl. environment-change shrink safety, lake exclusion from options |
| `tests/test_bfs.py`, `tests/test_dijkstra.py`, `tests/test_astar.py` | Per-finder correctness on controlled graphs (with `tests/conftest.py` fixtures `sample_graph`, `disconnected_graph`, `real_map`) |
| `tests/test_app_ui.py` | End-to-end AppTest: documentation loads, route planning for all algorithms, simulator changes, compact-toggle wiring |
| `tests/test_map_view.py` | Plotly map labels/layout invariants and compact-label mode |

### H.3 Extending the system

**Add an algorithm:** subclass `core.pathfinder.Pathfinder` with a
`name`, implement `find_path(start, goal) -> RouteResult` (validate via
`_validate_endpoints`, reset `explored_order`/`best_cost` per call,
populate them during search, measure with `time.perf_counter()`), then
register it in `ALGORITHM_REGISTRY` (`algorithms/__init__.py`). It then
automatically appears in `available_algorithms()`, the comparison
engine, the Plan a Route selector, and the visualizer dropdowns. Add
Teaching content (`EXPLANATIONS`/`PSEUDOCODE`) if it should be
explained in the app, and finder tests modelled on
`tests/test_bfs.py`.

**Add a comparison metric:** extend the row dict in
`ComparisonEngine.run` (keep `Median time (ms)` as the primary timing
column and existing columns stable for consumers), update the comparison
caption if interpretation changes, and pin the new behaviour with a
fake-finder test as in `test_warmup_run_is_excluded_and_median_is_primary`.

**Change visualization colours/states:** edit only `draw_graph` in
`components/algorithm_visualizer.py`; keep blocked (dashed red) and
congested (dotted amber) distinguishable, keep lake edges excluded,
and extend `tests/test_algorithm_visualizer.py` structural assertions
(artist properties, never pixel comparisons).

---

*See also: [ALGORITHMS.md](ALGORITHMS.md) (algorithm detail and fair
comparison rules), [ARCHITECTURE.md](ARCHITECTURE.md) (layering and
module responsibilities), [INTERFACES.md](INTERFACES.md) (shared result
contract), [CAMPUS_DATA.md](CAMPUS_DATA.md) (dataset provenance and
limitations), and the README's Deployment and Known Limitations sections.*
