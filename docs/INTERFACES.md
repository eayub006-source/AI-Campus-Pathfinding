# Shared Interfaces

**Project:** PAF-IAST Campus Pathfinding & Dynamic Route Optimizer
**Last updated:** PAF-IAST dataset branch (contract unchanged; endpoints are walkable locations only)

This document defines the result contract shared between the algorithm
workstream (BFS, Dijkstra, A\*, comparison) and the history/analytics
workstream. It exists so both teams can integrate without either side changing
working algorithm code.

---

## 1. Canonical in-code object

`core.models.RouteResult` — used by every algorithm and by the existing UI:

| Field | Type | Meaning |
| --- | --- | --- |
| `algorithm` | str | `BFS`, `Dijkstra`, or `A*` |
| `start` | str | Source location id (walkable location; landmarks such as Campus Lake are rejected) |
| `goal` | str | Destination location id |
| `found` | bool | Whether a route was found |
| `path` | list[str] | Ordered location ids, start → goal |
| `total_cost` | float | Sum of edge costs |
| `edge_count` | int | Number of edges |
| `explored_nodes` | int | Nodes expanded during search |
| `execution_time_ms` | float | Measured search time |
| `message` | str | Human-readable note |

`RouteResult.to_dict()` returns exactly these keys. `to_standard_dict()` adds
the aliases below **without** removing or renaming any existing key.

---

## 2. Shared serializable interface

```json
{
  "algorithm": "A*",
  "source": "Main Gate",
  "destination": "Library",
  "path": [],
  "total_cost": 0,
  "execution_time": 0,
  "explored_nodes": 0,
  "success": true
}
```

### Mapping

| Shared key | `RouteResult` key | Notes |
| --- | --- | --- |
| `algorithm` | `algorithm` | |
| `source` | `start` | id, or display name in serialized records |
| `destination` | `goal` | id, or display name |
| `path` | `path` | list of ids |
| `total_cost` | `total_cost` | |
| `execution_time` | `execution_time_ms` | milliseconds |
| `explored_nodes` | `explored_nodes` | |
| `success` | `found` | |
| — | `edge_count` | Optional in the shared shape; derived from `path` if absent |
| — | `message` | Optional |

---

## 3. Adapter

`services/result_adapter.py` converts either shape into a
`core.route_record.RouteRecord`:

```python
from services.route_history import RouteHistory

history = RouteHistory()
history.record_any(route_result)   # core.models.RouteResult
history.record_any(standard_dict)  # shared-interface dictionary
```

Both calls produce the same stored record. Invalid input raises `TypeError`.

---

## 4. Recorded history record

`core.route_record.RouteRecord` is the single shape stored and analysed:

`search_id`, `timestamp`, `algorithm`, `source_id`, `source_name`,
`destination_id`, `destination_name`, `found`, `path`, `path_names`,
`total_cost`, `edge_count`, `explored_nodes`, `execution_time_ms`,
`environment`, `message`.

`RouteRecord.from_dict()` accepts both canonical keys (`source_id`, `found`,
`execution_time_ms`) and shared aliases (`source`, `success`, `execution_time`).

---

## 5. Coordination rules

- Neither workstream edits the other's algorithm implementations.
- New shared fields are **additive**; existing keys are never renamed or
  removed.
- The comparison module may emit either `RouteResult` or a standard dict;
  history/analytics accept both.
- Tests for the adapter live in `tests/test_result_adapter.py`.

---

## 6. Route directions interface

`analysis/route_directions.py` exposes:

- `build_directions(campus_map, result) -> List[RouteStep]` — one frozen
  `RouteStep` per connection on the result path, with `from_id`/`to_id`,
  names, this leg's `distance` (the connection's current cost),
  `cumulative_distance`, a compass `bearing` derived from endpoint
  coordinates, and a human `instruction` (Head / Continue / Turn left /
  right / around). Congested legs are annotated with the base → current
  cost. A location missing from the map degrades to its ID string.
- `format_directions(campus_map, result) -> str` — the same content as a
  plain-text block (used for the Route Planner's download; no-route and
  same-location cases produce an explanatory message and no steps).

Bearings and turn words are approximations of the same approximate campus
layout documented in `docs/CAMPUS_DATA.md`; distances are distance units
from the graph, never invented from outside the dataset.

---

## 7. Live replanning interface

`services/route_service.py` exposes two pure helpers used by the Route
Planner to keep the cached `last_result` honest:

- `path_is_valid(campus_map, path)` — every node exists and is walkable and
  every consecutive pair has an existing, unblocked connection.
- `result_needs_replan(campus_map, result, start, goal, algorithm)` — true
  when the requested inputs differ from the result's, or its path is no
  longer travelable. An unreachable result with unchanged inputs is kept
  until the environment changes.

The Environment Simulator increments `env_generation` in session state on
every block/unblock/congestion/reset; each computed route stamps
`last_env_generation`. A mismatch (or a stale/invalid result) triggers an
automatic recompute through `RouteService.compute_route`, so selection and
environment changes never display a route over a blocked connection.
