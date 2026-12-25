"""
config.py
=========

Central configuration for the AI Campus Pathfinding & Dynamic Route Optimizer.

Keeping paths, constants, and tunable values here (instead of scattering them
across modules) makes the application easy to configure and extend.

This module contains no application logic.
"""

from __future__ import annotations

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
# Project root = the directory that contains this config.py file.
PROJECT_ROOT = Path(__file__).resolve().parent

DATA_DIR = PROJECT_ROOT / "data"
DOCS_DIR = PROJECT_ROOT / "docs"

CAMPUS_MAP_PATH = DATA_DIR / "campus_map.json"
ROUTE_HISTORY_CSV_PATH = DATA_DIR / "route_history.csv"
ROUTE_HISTORY_JSON_PATH = DATA_DIR / "route_history.json"
# SQLite is the default persistent store. Set ROUTE_HISTORY_DATABASE_URL (or
# DATABASE_URL) in the environment / Streamlit secrets to use a remote database
# instead — this keeps history durable on platforms with an ephemeral
# filesystem. Credentials are never stored here.
ROUTE_HISTORY_DB_PATH = DATA_DIR / "route_history.db"

# ---------------------------------------------------------------------------
# Graph model constants
# ---------------------------------------------------------------------------
# The campus graph is UNDIRECTED: every connection can be traversed in both
# directions at the same cost. This is applied consistently across the whole
# application (map loading, visualization, algorithms, and simulation).
GRAPH_IS_DIRECTED = False

# Valid connection statuses stored in the data file / session state.
STATUS_OPEN = "open"
STATUS_BLOCKED = "blocked"
VALID_STATUSES = (STATUS_OPEN, STATUS_BLOCKED)

# ---------------------------------------------------------------------------
# Algorithm registry
# ---------------------------------------------------------------------------
ALGORITHM_NAMES = ("BFS", "Dijkstra", "A*")
DEFAULT_ALGORITHM = "Dijkstra"

# ---------------------------------------------------------------------------
# Environment simulation defaults
# ---------------------------------------------------------------------------
# Multiplier applied to an edge's base cost to simulate congestion.
CONGESTION_MULTIPLIER = 2.0
MIN_EDGE_COST = 0.0  # Dijkstra/A* require non-negative weights.

# ---------------------------------------------------------------------------
# A* heuristic
# ---------------------------------------------------------------------------
# h(n) = HEURISTIC_SCALE * euclidean_distance(n, goal).
# 1.0 is admissible for this map (edge costs are >= straight-line distances).
HEURISTIC_SCALE = 1.0
HEURISTIC_NAME = "scaled_euclidean"

# ---------------------------------------------------------------------------
# Runtime / persistence
# ---------------------------------------------------------------------------
# When True, every successful (and failed) route request is appended to the
# on-disk route history files.
PERSIST_ROUTE_HISTORY = True
MAX_HISTORY_RECORDS = 1000

# ---------------------------------------------------------------------------
# UI defaults
# ---------------------------------------------------------------------------
APP_TITLE = "PAF-IAST Campus Pathfinding & Dynamic Route Optimizer"
APP_SUBTITLE = "COMP-212L · Programming for AI Lab · PAF-IAST Haripur"

# ---------------------------------------------------------------------------
# Campus dataset provenance
# ---------------------------------------------------------------------------
# Every location and connection carries a confidence flag. ``verified`` is
# reserved for positions backed by independent mapping evidence; anything
# inferred from written descriptions is ``approximate``. The dataset ships
# with no ``unverified`` entries — uncertainty is expressed as ``approximate``.
CONFIDENCE_VERIFIED = "verified"
CONFIDENCE_APPROXIMATE = "approximate"
VALID_CONFIDENCES = (CONFIDENCE_VERIFIED, CONFIDENCE_APPROXIMATE)
DEFAULT_CONFIDENCE = CONFIDENCE_APPROXIMATE

# Accent color used across the dashboard and visualizations.
ACCENT_COLOR = "#2563EB"


def ensure_directories() -> None:
    """Create data/docs directories if they do not exist.

    Safe to call repeatedly. Used at application startup so the app runs
    locally with no manual setup.
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)


def env_flag(name: str, default: bool = False) -> bool:
    """Read a boolean environment variable (for optional configuration)."""
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}
