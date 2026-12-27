# PAF-IAST Campus Data

**Dataset:** `data/campus_map.json` (schema version 2.0)
**Generator/validator:** `tools/build_campus_map.py`
**Status:** approximate layout — not a surveyed map

---

## 1. What this dataset is

`data/campus_map.json` models the Pak-Austria Fachhochschule: Institute of
Applied Sciences and Technology (PAF-IAST) campus at Mang, Khanpur Road,
Haripur, Khyber Pakhtunkhwa, as an undirected weighted graph for the
pathfinding coursework app.

| Item | Count |
| --- | --- |
| Locations (nodes) | 29 |
| Connections (edges) | 43 |
| Walkable / routable locations | 28 |
| Non-walkable landmarks | 1 (`campus_lake`) |
| Routable (walkable–walkable) connections | 39 |
| Lakeside context edges incident to the lake | 4 |
| Locations marked `verified` | 1 (`campus_lake`) |
| Locations marked `approximate` | 28 |
| Connections marked `approximate` | 43 |

The counts are deliberate. The graph was **not** reduced or padded to hit a
round number; every node is a named facility mentioned in official/STZA
sources and every edge is an inferred pedestrian link needed for realistic
movement (see §4).

## 2. Confidence model — read this before trusting a coordinate

No public source publishes building-level coordinates or a walkable-path map
for PAF-IAST (OpenStreetMap has no campus building footprints for this site).
The dataset therefore carries explicit provenance instead of pretending to be
surveyed:

- **`verified`** is reserved for a position supported by independent mapping
  evidence. Only **Campus Lake** qualifies: its modelled centre maps to
  approximately 33.90715, 72.91894, matching the OpenStreetMap "Mang Lake"
  feature, and the university describes "a natural lake in the middle of the
  campus".
- **`approximate`** means the facility exists (official/STZA/HEC sources) but
  its position and connecting paths are inferred. All 28 other locations and
  all 43 connections are `approximate`.
- Each location has a `source` string citing where the facility/position
  came from; each connection has an `evidence` string. The connection field
  is called `evidence`, not `source`, because `source`/`destination` already
  mean the edge endpoints.
- Dataset-level `meta.accuracy` states the same limitation in plain English
  and is surfaced in the UI as an "approximate layout" notice.

If a future contributor obtains a surveyed campus plan or GPS walk, they
should flip the affected entries to `verified`, cite the new source, and
re-run the generator/tests. Until then, **do not upgrade confidence to make
the map look more certain**.

## 3. Coordinates and costs

- `meta.reference_latitude/longitude` is the campus anchor
  (33.9087056, 72.9175722 — Wikipedia/HEC institution profile).
- `x`/`y` are metres in a local tangent-plane projection centred on that
  anchor (`coordinate_units: metres_local_tangent_plane`):
  `x` = easting (m), `y` = northing (m). The map axis titles are taken from
  this metadata.
- `latitude`/`longitude` (WGS84) are derived from `x`/`y` with the same
  tangent plane and stored for verification. They inherit the `approximate`
  confidence of the position (except the lake, above).
- Edge `base_cost` is the straight-line distance between endpoints multiplied
  by a small detour factor (1.05–1.25) representing a walked path rather than
  a straight line. Costs are therefore in approximate metres and are always
  ≥ the straight-line distance, which keeps the Euclidean A\* heuristic
  admissible (§5).

Campus extent is roughly 950 m × 780 m in this model.

## 4. Realism rules (enforced by the generator)

`tools/build_campus_map.py` rejects a dataset that violates either rule:

1. **No path through a building.** No edge may pass within 30 m of any third
   location it does not connect to.
2. **No path through an inaccessible area.** No walkable edge may enter the
   modelled lake obstacle (70 m radius around Campus Lake). Edges incident
   to the lake are "lakeside" sightlines drawn for context; because the lake
   is non-walkable they are excluded from routing entirely.

The validator also checks: known endpoints, no duplicates/self-loops,
connectivity of the 28-node walkable graph, and cost ≥ straight-line
distance for every edge.

### Campus Lake is a landmark, not a node

`campus_lake` has `walkable: false`. Consequences, all covered by tests:

- `CampusMap.neighbors()` returns no lake edges, and `edge_cost()` returns
  `None` for them, so BFS/Dijkstra/A\* can neither route through nor end on
  the lake. The pathfinders also reject lake endpoints explicitly.
- The Route Planner never offers the lake as start/destination
  (`RouteService.location_names()` is walkable-only) and
  `validate_selection()` rejects it with a friendly message.
- The Environment Simulator does not offer lake edges for blocking/congestion.
- The map still draws the lake (sky-blue diamond) and its lakeside edges
  (pale dotted) for orientation.

## 5. Algorithm integration

The dataset was exercised against the unchanged BFS, Dijkstra, and A\*
implementations. Representative results (all Dijkstra = A\* cost):

| Route | Dijkstra / A\* cost (m) | Edges | Notes |
| --- | --- | --- | --- |
| Main Gate → FITP Technology Park | 1189.30 | 6 | A\* explores fewer nodes |
| Main Gate → Girls Hostel | 678.3 | 4 | A\* explores fewer nodes |
| Library → Cafeteria | 300.2 | 2 | via FCAAD |
| Business Incubation Center → Boys Hostel | differs by algorithm objective | — | BFS minimises edges, not cost |
| Main Gate → Transport Office (only edge blocked) | not found | — | genuine unreachable case |

## 6. Regenerating and validating

Edit the `NODES`/`EDGES` tables in `tools/build_campus_map.py` (the single
source of truth), then:

```bash
python tools/build_campus_map.py            # regenerate data/campus_map.json
python tools/build_campus_map.py --check    # validate only, write nothing
python -m pytest tests/test_paf_iast_dataset.py -q
```

Do not hand-edit `data/campus_map.json` for structural changes — regeneration
would overwrite them and bypass the clearance/connectivity checks.

## 7. Sources

Cited per-location in the dataset (`source` fields) and in
`tools/build_campus_map.py`:

- paf-iast.edu.pk — About, Faculties, Research Centers, BIC, ORIC,
  admissions, news and campus-life pages (facility existence).
- stza.gov.pk PAF-IAST profile — Special Technology Zone, parking, cafeteria.
- Wikipedia / HEC institution profile — campus anchor coordinate.
- OpenStreetMap via the Overpass API — Mang Lake position, Mang Road /
  Khanpur Road access (OSM has no PAF-IAST building footprints).

## 8. Known limitations

- Building positions are layout inferences, not measurements; expect tens of
  metres of error for individual buildings.
- Paths are inferred pedestrian links, not a surveyed footpath network.
- Costs are approximate walking metres (distance × detour), not timed walks.
- No indoor/multi-floor routing, opening hours, or accessibility attributes.
- No real basemap: rendering is schematic. Multi-floor support and an
  OSM/Leaflet basemap are designed (not implemented) in
  [`MULTI_FLOOR_AND_REAL_MAP.md`](MULTI_FLOOR_AND_REAL_MAP.md), including
  the verified data each would require.
