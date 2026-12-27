# Multi-floor and Real-map Feasibility

> **Status: architecture and feasibility only — neither feature is
> implemented.** The shipped dataset (`data/campus_map.json`) is a single
> outdoor, planar approximation of the PAF-IAST campus: 29 locations
> (28 walkable + Campus Lake as a non-walkable landmark) and 43 connections
> (39 routable walkable–walkable). This document records what the current
> model supports, what each feature would require, and why neither was
> built now: both are blocked on **verified data**, not on code. Inventing
> floor layouts or surveyed coordinates would fabricate navigation
> accuracy, so no such data was added.

---

## 1. Current model (verified)

- Each `Location` carries planar `x`/`y` (approximate metres, used for
  rendering, distances, and the A* heuristic), approximate
  `latitude`/`longitude`, a `category`, a `confidence`
  (`verified`/`approximate`), a `source`, and a `walkable` flag.
  Confidence today: 1 verified (Campus Lake), 28 approximate (see
  [`CAMPUS_DATA.md`](CAMPUS_DATA.md) §2).
- Each `Connection` carries `source`, `destination`, `base_cost`, and a
  runtime `status` (`open`/`blocked`), plus provenance metadata.
- Invariants enforced by `tools/build_campus_map.py --check` at generation
  time and by `tests/test_paf_iast_dataset.py` against the shipped JSON:
  unique IDs, existing endpoints, no self-loops or duplicate edges, edge
  cost ≥ straight-line distance (A* admissibility), edges clear of
  buildings/lake, and a connected walkable graph.
- Routing adjacency (`CampusMap.neighbors`) only ever exposes walkable,
  routable neighbours; the lake is context-only.

---

## 2. Multi-floor routing

### Why it is not implemented

A floor-aware router needs, per building: the number of floors, an
entrance position per floor, stair/lift shaft positions per floor, and
which links are step-free. None of that has been measured or published in
a source we can cite for this dataset. Guessing floor counts or shaft
positions would produce plausible-looking but wrong directions, so the
feature is deferred until verified data exists (checklist below).

### Proposed additive schema (backwards compatible)

Old JSON must keep loading unchanged, so every field is optional with a
default:

| Field | Type / default | Meaning |
| --- | --- | --- |
| `Location.floor` | `int`, default `0` | Floor of this location; `0` = ground/outdoor context as today |
| `Location.category` | existing | Gains `stairs` / `lift` landing locations (one per shaft per floor) |
| `Connection.kind` | `horizontal` (default) / `vertical` | Vertical links join landings of one shaft on adjacent floors |
| `Connection.accessible` | `bool`, default `True` | `False` for stairs-only links |

Stair/lift landings are ordinary `Location`s at (nearly) the same `x`/`y`
on different floors; vertical connections join them. The dataset `meta`
block gains a schema version so loaders can tell layouts apart.

### Routing impact: none structural

BFS, Dijkstra, and A* already run on any graph; multi-floor is a larger
graph, not a new algorithm:

- **Heuristic stays admissible without changes.** Keep the planar
  Euclidean heuristic. Any start→goal path costs at least the sum of its
  horizontal edge costs (vertical edges cost ≥ 0), each horizontal edge
  costs ≥ its straight-line length (existing invariant), and by the
  triangle inequality that sum is ≥ the straight-line start→goal
  distance. So `h` never overestimates — the same argument that justifies
  today's "admissible on this dataset" label.
- **Accessibility** becomes a neighbours filter alongside the existing
  blocked-edge filter (`accessible_only=True` excludes stairs-only
  vertical links), mirroring how blocked edges are already handled.
- **Directions** gain vertical steps ("Take the stairs at X from floor 1
  to floor 2, 6 m") via additive `RouteStep` fields (`from_floor`,
  `to_floor`, `vertical_kind`); horizontal legs are unchanged.

### UI impact

- Endpoint selectors gain a floor choice for indoor locations.
- The map can render one floor at a time (filter locations by `floor`,
  always showing outdoor context), reusing the existing Plotly renderer.
- The Environment Simulator can block a shaft or a floor link with the
  same machinery that blocks outdoor connections today.

### Validator extensions (when data arrives)

In `tools/build_campus_map.py` `validate()` plus matching dataset tests:

- vertical links only between same-shaft landings on adjacent floors;
- every (building, floor) entrance reachable in the full graph **and** in
  the accessible-only subgraph (no floor reachable only by stairs);
- vertical edge costs > 0; horizontal invariant (cost ≥ straight-line)
  unchanged.

### Data required to unblock (the actual blocker)

Per building: floor count; entrance coordinates per floor; stair/lift
shaft coordinates per floor; step-free routes between entrances and
shafts. Acceptable sources: official building plans from the university,
or an on-site survey recorded with the same `source`/`confidence`
discipline as the outdoor dataset. Each location upgraded this way is
marked `verified` with its source, exactly as the outdoor data is managed
today.

---

## 3. Real-map (OpenStreetMap / Leaflet) basemap

### Current state

Coordinates are approximate by design (see
[`CAMPUS_DATA.md`](CAMPUS_DATA.md) §8: building positions are layout
inferences, expect tens of metres of error). The app renders its own
schematic Plotly map, which works fully offline with no external service.

### Options

**A. Basemap underlay (Leaflet + OSM tiles under existing nodes).**
Feasible technically — Streamlit's `st.components.v1.html` can host a
Leaflet map in an iframe on Streamlit Community Cloud — but the
approximate node positions would visibly mismatch real buildings, and
click-to-select interaction needs `postMessage` plumbing between the
iframe and Streamlit. It also needs internet access, so the schematic
must remain the fallback/default for offline classrooms.

**B. Route on the OSM graph.** A much larger data project: OSM footpath
coverage around the campus varies, the OSM graph and this dataset would
need reconciliation, and distances/directions would change meaning. Not
recommended as a drop-in replacement.

### Licensing and cost notes (no paid API required)

- **OSM data** is © OpenStreetMap contributors under the **ODbL**:
  attribution is required, and share-alike can apply to derived
  databases — publishing an adapted node/edge dataset may trigger ODbL
  obligations. Take advice before shipping derived data.
- **Leaflet** itself is BSD-2-Clause (free, attribution in docs).
- **Tiles**: the free `tile.openstreetmap.org` servers are for light
  interactive use under the OSM tile usage policy; production/heavy use
  needs a tile provider (paid tiers exist) or self-hosted tiles
  (storage/bandwidth/ops cost). Vector tiles (e.g. PMTiles) are the cheap
  self-hosted alternative.
- **No paid API is required to prototype option A**; the costs are
  operational (tile hosting) and legal (ODbL review), not per-call fees.

### Recommendation

Keep the schematic map as the default and offline fallback. Revisit a
basemap underlay only after a latitude/longitude survey upgrades node
confidence (the dataset already carries approximate lat/lng + sources as
the starting point), when nodes would sit on the right buildings.

---

## 4. Improving the campus data (the supported path today)

1. Survey or source a correction for a location/edge (university plans,
   GPS walk, official pages) and record it in the builder's specifications
   in `tools/build_campus_map.py` with its `source`; upgrade `confidence`
   to `verified` only for measured data.
2. Regenerate: `python tools/build_campus_map.py --check` must pass
   (structure, clearance, admissibility, connectivity).
3. Run the dataset tests: `python -m pytest tests/test_paf_iast_dataset.py`.

---

## 5. Decision summary

| Feature | Status | Code readiness | Data readiness |
| --- | --- | --- | --- |
| Multi-floor routing | **Not implemented** — architecture above | Algorithms/UI need only additive fields + filters | **Blocked**: no verified floor/shaft/entrance data |
| Real basemap (OSM/Leaflet) | **Not implemented** — feasibility above | Prototype possible via iframe; offline fallback stays schematic | **Blocked**: approximate lat/lng; needs survey + ODbL review + tile-hosting decision |
| Campus-data validation | **Implemented** (builder `--check` + dataset tests) | — | Ongoing per §4 |
