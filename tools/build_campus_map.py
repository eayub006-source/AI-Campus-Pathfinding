#!/usr/bin/env python3
"""
tools/build_campus_map.py
=========================

Regenerate ``data/campus_map.json`` — the university campus dataset —
from a single source of truth, and validate it.

Run from the project root:

    python tools/build_campus_map.py            # write data/campus_map.json
    python tools/build_campus_map.py --check    # validate only, change nothing

Why this script exists
----------------------
The campus positions are **approximate** (see ``docs/CAMPUS_DATA.md``): no
public source publishes building-level coordinates or a walkable-path map for
the campus. Editing the JSON by hand is error-prone, so the dataset is generated
and checked here. The checks encode the two realism rules the dataset must
satisfy:

1. **No path through a building.** No edge may pass within
   ``BUILDING_CLEARANCE_M`` of a *third* location (its endpoints are excluded).
2. **No path through an inaccessible area.** No walkable edge may enter the
   modelled lake obstacle (``LAKE_RADIUS_M``).

It also checks connectivity of the walkable graph and that every edge cost is
at least the straight-line distance between its endpoints, which keeps the
Euclidean A* heuristic admissible.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Tuple

# ---------------------------------------------------------------------------
# Paths / constants
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import config  # noqa: E402

DEFAULT_OUTPUT = config.CAMPUS_MAP_PATH

#: Campus reference point (Wikipedia / HEC institution profile).
LAT0 = 33.9087056
LON0 = 72.9175722

#: Local tangent-plane conversion (metres per degree).
M_PER_DEG_LAT = 110574.0
M_PER_DEG_LON = 111320.0 * math.cos(math.radians(LAT0))

#: Non-walkable landmark: drawn on the map, never used as a routing node.
LAKE_ID = "campus_lake"
LAKE_RADIUS_M = 70.0

#: Minimum distance a path may pass from a building it does not connect.
BUILDING_CLEARANCE_M = 30.0

#: Named sources, cited in docs/CAMPUS_DATA.md and in the dataset meta.
SOURCES = [
    "official university website (About, Faculties, Research Centers, BIC, "
    "ORIC, admissions, news)",
    "stza.gov.pk (Special Technology Zone profile)",
    "Wikipedia / HEC institution profile (campus coordinate)",
    "OpenStreetMap via Overpass API (Mang Lake, Mang Road, Khanpur Road)",
    "educatly.com institutional profile (facility list)",
]

META = {
    "name": "University Campus (approximate)",
    "description": (
        "Approximate layout of the university campus. Positions are "
        "indicative, not surveyed."
    ),
    "directed": False,
    "version": "2.0",
    "coordinate_units": "metres_local_tangent_plane",
    "reference_latitude": LAT0,
    "reference_longitude": LON0,
    "projection": (
        "x = easting (m), y = northing (m) from the reference point; "
        "latitude/longitude derived with a local tangent plane "
        f"({M_PER_DEG_LAT:.0f} m/deg latitude, {M_PER_DEG_LON:.0f} m/deg "
        "longitude)."
    ),
    "accuracy": (
        "Campus-level anchor verified against an independent map source. "
        "Building positions are approximate; see each location's 'confidence'."
    ),
    "sources": SOURCES,
    "regenerate": "python tools/build_campus_map.py",
}

# ---------------------------------------------------------------------------
# Locations
# ---------------------------------------------------------------------------
# (id, name, category, x, y, confidence, source, description)
NODES: List[Tuple] = [
    (
        "main_gate",
        "Main Gate",
        "entrance",
        -390,
        -120,
        "approximate",
        "official university website address (Khanpur Road, Mang)",
        "Primary entrance from the main road.",
    ),
    (
        "parking_area",
        "Parking Area",
        "parking",
        -330,
        -230,
        "approximate",
        "STZA zone page (parking facilities)",
        "Visitor and staff parking.",
    ),
    (
        "transport_office",
        "Transport Office",
        "services",
        -350,
        -30,
        "approximate",
        "official university website admissions page (transport contact)",
        "Campus transport desk.",
    ),
    (
        "admin_block",
        "Administration Block",
        "admin",
        -260,
        -110,
        "approximate",
        "official university website BIC contact (Admin Block, Mang Haripur)",
        "University administration offices.",
    ),
    (
        "admissions_block",
        "Admissions Block",
        "admin",
        -280,
        20,
        "approximate",
        "official university website admissions office",
        "Admissions and student records.",
    ),
    (
        "smart_classroom_complex",
        "Smart Classroom Complex",
        "academic",
        -180,
        -140,
        "approximate",
        "official university website (smart classrooms)",
        "Interactive smart classrooms.",
    ),
    (
        "fcaad_block",
        "Faculty of Computing, Art, Architecture & Design (FCAAD)",
        "academic",
        -140,
        -260,
        "approximate",
        "official university website faculties",
        "Computing and design faculty.",
    ),
    (
        "fest_block",
        "Faculty of Engineering, Sciences & Technology (FEST)",
        "academic",
        -120,
        -40,
        "approximate",
        "official university website faculties",
        "Engineering and sciences faculty.",
    ),
    (
        "fls_block",
        "Faculty of Life Sciences (FLS)",
        "academic",
        -170,
        110,
        "approximate",
        "official university website faculties",
        "Life sciences faculty.",
    ),
    (
        "fms2_block",
        "Faculty of Management & Social Sciences (FMS2)",
        "academic",
        -30,
        60,
        "approximate",
        "official university website faculties",
        "Management and social sciences.",
    ),
    (
        "library",
        "Library",
        "academic",
        -60,
        -120,
        "approximate",
        "official university website / Wikipedia (library with group cubicles)",
        "Central library and reading rooms.",
    ),
    (
        "auditorium",
        "Auditorium",
        "event",
        40,
        -350,
        "approximate",
        "official university website / Wikipedia (auditoriums)",
        "Large events and presentations.",
    ),
    (
        "data_center_hpc",
        "Data Center & HPC Facility",
        "research",
        60,
        240,
        "approximate",
        "official university website news (Data Center and HPC facility)",
        "Data center and high-performance computing.",
    ),
    (
        "campus_lake",
        "Campus Lake",
        "landmark",
        127,
        -172,
        "verified",
        "OSM 'Mang Lake' 33.90715, 72.91894; official university website "
        "('natural lake in the middle of the campus')",
        "Natural spring-fed lake at the centre of campus. Landmark only: not a "
        "traversable route node.",
    ),
    (
        "sino_pak_ai_center",
        "Sino-Pak Center for Artificial Intelligence",
        "research",
        240,
        40,
        "approximate",
        "official university website research centers",
        "Artificial intelligence research centre.",
    ),
    (
        "oric",
        "Office of Research, Innovation & Commercialization (ORIC)",
        "research",
        300,
        -80,
        "approximate",
        "official university website ORIC",
        "Research commercialisation office.",
    ),
    (
        "c_transport_railway",
        "Center of Excellence in Transportation / Railway Engineering (COETRE)",
        "research",
        400,
        60,
        "approximate",
        "official university website COETRE",
        "Transportation and railway engineering centre.",
    ),
    (
        "c_mineral_resource",
        "Mineral Resource Engineering Center",
        "research",
        420,
        200,
        "approximate",
        "official university website research centers",
        "Mineral resource engineering research.",
    ),
    (
        "c_agriculture_food",
        "Agriculture & Food Technologies Center",
        "research",
        280,
        240,
        "approximate",
        "official university website research centers",
        "Agriculture and food technologies research.",
    ),
    (
        "technology_park_fitp",
        "Faculty Innovation & Technology Park (FITP)",
        "innovation",
        560,
        -80,
        "approximate",
        "official university website / STZA",
        "Technology park and special technology zone.",
    ),
    (
        "business_incubation_center",
        "Business Incubation Center (BIC)",
        "innovation",
        480,
        -240,
        "approximate",
        "official university website BIC",
        "Startup incubation centre.",
    ),
    (
        "badminton_volleyball_courts",
        "Badminton & Volleyball Courts",
        "sports",
        -120,
        -350,
        "approximate",
        "Wikipedia / official university website campus life",
        "Badminton and volleyball courts.",
    ),
    (
        "cricket_ground",
        "Cricket Ground",
        "sports",
        200,
        -390,
        "approximate",
        "Wikipedia / official university website campus life",
        "Cricket ground.",
    ),
    (
        "football_ground",
        "Football Ground",
        "sports",
        380,
        -390,
        "approximate",
        "Wikipedia / official university website campus life",
        "Football ground.",
    ),
    (
        "jogging_track",
        "Jogging Track",
        "sports",
        520,
        -390,
        "approximate",
        "Wikipedia / official university website campus life",
        "Running track spur in the sports zone.",
    ),
    (
        "dining_hall",
        "Dining Hall",
        "dining",
        -70,
        240,
        "approximate",
        "official university website (dining halls)",
        "Student dining facility.",
    ),
    (
        "boys_hostel",
        "Boys Hostel",
        "residential",
        140,
        320,
        "approximate",
        "official university website / Wikipedia (hostels)",
        "Male student residence.",
    ),
    (
        "girls_hostel",
        "Girls Hostel",
        "residential",
        -140,
        320,
        "approximate",
        "official university website / Wikipedia (hostels)",
        "Female student residence.",
    ),
    (
        "cafeteria",
        "Cafeteria",
        "dining",
        -240,
        -290,
        "approximate",
        "STZA (cafeteria / dining)",
        "Food and beverage outlet.",
    ),
]

# ---------------------------------------------------------------------------
# Walkable paths
# ---------------------------------------------------------------------------
# (source, destination, detour factor). ``base_cost`` is the straight-line
# distance multiplied by the detour factor, so costs are always >= the
# straight-line distance and the Euclidean A* heuristic stays admissible.
EDGES: List[Tuple[str, str, float]] = [
    # Entry spine
    ("main_gate", "admin_block", 1.05),
    ("main_gate", "parking_area", 1.05),
    ("main_gate", "transport_office", 1.05),
    ("admin_block", "admissions_block", 1.10),
    ("admin_block", "smart_classroom_complex", 1.10),
    ("parking_area", "cafeteria", 1.10),
    ("admissions_block", "fls_block", 1.15),
    # Academic spine
    ("smart_classroom_complex", "fest_block", 1.10),
    ("smart_classroom_complex", "fcaad_block", 1.10),
    ("smart_classroom_complex", "library", 1.10),
    ("fcaad_block", "library", 1.15),
    ("fcaad_block", "cafeteria", 1.10),
    ("fest_block", "library", 1.15),
    ("fest_block", "fms2_block", 1.10),
    ("library", "campus_lake", 1.05),
    ("library", "sino_pak_ai_center", 1.15),
    ("fms2_block", "fls_block", 1.10),
    ("fms2_block", "dining_hall", 1.10),
    ("fls_block", "dining_hall", 1.10),
    # Lakeside (drawn, but not routable because the lake is non-walkable)
    ("campus_lake", "auditorium", 1.05),
    ("campus_lake", "oric", 1.05),
    ("campus_lake", "cricket_ground", 1.05),
    # Residential
    ("dining_hall", "data_center_hpc", 1.10),
    ("dining_hall", "boys_hostel", 1.10),
    ("boys_hostel", "girls_hostel", 1.10),
    ("girls_hostel", "fls_block", 1.10),
    ("data_center_hpc", "c_agriculture_food", 1.10),
    ("data_center_hpc", "c_transport_railway", 1.20),
    # Research
    ("sino_pak_ai_center", "oric", 1.10),
    ("oric", "c_transport_railway", 1.10),
    ("c_transport_railway", "c_mineral_resource", 1.10),
    ("c_mineral_resource", "c_agriculture_food", 1.15),
    # Innovation
    ("oric", "technology_park_fitp", 1.10),
    ("technology_park_fitp", "business_incubation_center", 1.15),
    ("business_incubation_center", "football_ground", 1.20),
    # Sports
    ("cafeteria", "badminton_volleyball_courts", 1.10),
    ("badminton_volleyball_courts", "auditorium", 1.10),
    ("auditorium", "cricket_ground", 1.10),
    ("cricket_ground", "football_ground", 1.10),
    ("football_ground", "jogging_track", 1.05),
    # Additional pedestrian links
    ("parking_area", "fcaad_block", 1.20),
    ("sino_pak_ai_center", "c_agriculture_food", 1.20),
    ("auditorium", "library", 1.25),
]

EDGE_EVIDENCE = "inferred pedestrian path (no public path map)"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def to_lat_lon(x: float, y: float) -> Tuple[float, float]:
    """Convert local metres to WGS84 using the local tangent plane."""
    return LAT0 + y / M_PER_DEG_LAT, LON0 + x / M_PER_DEG_LON


def _seg_point_distance(p, a, b) -> float:
    """Shortest distance from point ``p`` to segment ``a``–``b``."""
    px, py = p
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length_sq))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def build() -> Tuple[List[dict], List[dict]]:
    """Return ``(locations, connections)`` ready for the JSON file."""
    locations: List[dict] = []
    for loc_id, name, category, x, y, confidence, source, description in NODES:
        lat, lon = to_lat_lon(x, y)
        locations.append(
            {
                "id": loc_id,
                "name": name,
                "category": category,
                "x": float(x),
                "y": float(y),
                "description": description,
                "latitude": round(lat, 7),
                "longitude": round(lon, 7),
                "confidence": confidence,
                "source": source,
                "walkable": loc_id != LAKE_ID,
            }
        )

    by_id = {loc["id"]: loc for loc in locations}
    connections: List[dict] = []
    for source, destination, detour in EDGES:
        a, b = by_id[source], by_id[destination]
        straight = math.hypot(b["x"] - a["x"], b["y"] - a["y"])
        connections.append(
            {
                "source": source,
                "destination": destination,
                "base_cost": round(straight * detour, 1),
                "status": config.STATUS_OPEN,
                "confidence": config.CONFIDENCE_APPROXIMATE,
                "evidence": EDGE_EVIDENCE,
            }
        )
    return locations, connections


def validate(locations: List[dict], connections: List[dict]) -> List[str]:
    """Return a list of problems; empty means the dataset is acceptable."""
    problems: List[str] = []
    by_id: Dict[str, dict] = {loc["id"]: loc for loc in locations}
    ids = set(by_id)

    if len(ids) != len(NODES):
        problems.append("duplicate location ids")

    pairs = set()
    for conn in connections:
        a, b = conn["source"], conn["destination"]
        if a not in ids or b not in ids:
            problems.append(f"unknown endpoint {a}-{b}")
        pair = frozenset((a, b))
        if len(pair) != 2:
            problems.append(f"self loop on {a}")
        if pair in pairs:
            problems.append(f"duplicate edge {a}-{b}")
        pairs.add(pair)

    # Rule 1 + 2: no path through a building and none through the lake.
    for conn in connections:
        a, b = by_id[conn["source"]], by_id[conn["destination"]]
        pa, pb = (a["x"], a["y"]), (b["x"], b["y"])
        for node_id, node in by_id.items():
            if node_id in (a["id"], b["id"]):
                continue
            distance = _seg_point_distance((node["x"], node["y"]), pa, pb)
            if node_id == LAKE_ID:
                limit, kind = LAKE_RADIUS_M, "lake"
            else:
                limit, kind = BUILDING_CLEARANCE_M, "building"
            if distance < limit:
                problems.append(
                    f"edge {a['id']}-{b['id']} passes {distance:.1f} m from "
                    f"{kind} {node_id} (limit {limit:.0f} m)"
                )

    # Connectivity of the walkable graph (landmarks excluded).
    adjacency = {node_id: set() for node_id in ids}
    for conn in connections:
        a, b = conn["source"], conn["destination"]
        if a == LAKE_ID or b == LAKE_ID:
            continue
        adjacency[a].add(b)
        adjacency[b].add(a)
    walkable = ids - {LAKE_ID}
    seen, stack = set(), [sorted(walkable)[0]]
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        stack.extend(adjacency[node])
    if seen != walkable:
        problems.append(f"walkable graph is disconnected: {sorted(walkable - seen)}")

    # Admissibility: cost >= straight-line distance.
    for conn in connections:
        a, b = by_id[conn["source"]], by_id[conn["destination"]]
        straight = math.hypot(b["x"] - a["x"], b["y"] - a["y"])
        if conn["base_cost"] < straight - 1e-9:
            problems.append(
                f"edge {a['id']}-{b['id']} cost {conn['base_cost']} is below "
                f"its straight-line distance {straight:.1f}"
            )
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        "-o",
        default=str(DEFAULT_OUTPUT),
        help=f"output path (default: {DEFAULT_OUTPUT})",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="validate only; do not write the file",
    )
    args = parser.parse_args()

    locations, connections = build()
    problems = validate(locations, connections)

    print(f"locations: {len(locations)}")
    print(f"connections: {len(connections)}")
    walkable = [loc for loc in locations if loc["walkable"]]
    print(
        f"walkable locations: {len(walkable)} "
        f"({len(locations) - len(walkable)} landmark)"
    )
    confidence_counts = {
        c: sum(1 for loc in locations if loc["confidence"] == c)
        for c in config.VALID_CONFIDENCES
    }
    print(f"confidence: {confidence_counts}")
    if problems:
        print("\nVALIDATION FAILED:")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(
        "\nvalidation: OK (no path through a building or the lake, "
        "walkable graph connected, costs admissible)"
    )

    if args.check:
        return 0

    payload = {
        "meta": META,
        "locations": locations,
        "connections": connections,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
