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

# Valid connection statuses stored in the data file / session state.
STATUS_OPEN = "open"
STATUS_BLOCKED = "blocked"
VALID_STATUSES = (STATUS_OPEN, STATUS_BLOCKED)

# ---------------------------------------------------------------------------
# Algorithm defaults
# ---------------------------------------------------------------------------
# The registry of available algorithms lives in ``algorithms/__init__.py``;
# only the default selection is configured here.
DEFAULT_ALGORITHM = "Dijkstra"

# ---------------------------------------------------------------------------
# Environment simulation defaults
# ---------------------------------------------------------------------------
# Multiplier applied to an edge's base cost to simulate congestion.
CONGESTION_MULTIPLIER = 2.0

# ---------------------------------------------------------------------------
# A* heuristic
# ---------------------------------------------------------------------------
# h(n) = HEURISTIC_SCALE * euclidean_distance(n, goal).
# 1.0 is admissible for this map (edge costs are >= straight-line distances).
HEURISTIC_SCALE = 1.0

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

# Interface palette, shared by the stylesheet (components/theme.py) and the
# Plotly figures. Mirror changes in .streamlit/config.toml.
ACCENT_COLOR = "#2A6BE0"
POSITIVE_COLOR = "#0E9F6E"
INK_COLOR = "#1D2530"
MUTED_COLOR = "#626B78"
LINE_COLOR = "#E4E4DE"
SURFACE_COLOR = "#FFFFFF"
CANVAS_COLOR = "#F7F7F4"
FONT_FAMILY = (
    "-apple-system, BlinkMacSystemFont, 'SF Pro Text', Inter, 'Segoe UI', "
    "Roboto, sans-serif"
)

# One fixed colour per algorithm, so a filter never repaints a series. The
# trio was checked for colour-vision-deficiency separation and contrast.
ALGORITHM_COLORS = {
    "BFS": "#C2570C",
    "Dijkstra": ACCENT_COLOR,
    "A*": POSITIVE_COLOR,
}


# Environment variables deployment providers commonly use to expose the
# deployed commit. ``APP_GIT_SHA`` is this project's explicit override
# (set it as a build arg / environment variable / Streamlit secret).
_COMMIT_ENV_VARS = (
    "APP_GIT_SHA",
    "GIT_SHA",
    "COMMIT_SHA",
    "GITHUB_SHA",
    "RENDER_GIT_COMMIT",
    "VERCEL_GIT_COMMIT_SHA",
)


def runtime_commit_sha(
    repo_root: Path | None = None, override: str | None = None
) -> str:
    """Best-effort identifier for the commit currently running.

    Resolution order: explicit ``override`` (e.g. a Streamlit secret),
    provider environment variables, then a local ``.git/HEAD``. Returns
    ``""`` when nothing identifies the build — callers must display that
    honestly as "unknown" rather than guessing. Note that container
    images built from this repository exclude ``.git`` (see
    ``.dockerignore``), so Docker deployments should pass
    ``--build-arg APP_GIT_SHA=...``.
    """
    if override and override.strip():
        return override.strip()
    for name in _COMMIT_ENV_VARS:
        value = os.getenv(name, "").strip()
        if value:
            return value

    root = Path(repo_root) if repo_root is not None else PROJECT_ROOT
    head_file = root / ".git" / "HEAD"
    try:
        head = head_file.read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    if head.startswith("ref:"):
        ref = head[4:].strip()
        try:
            return (root / ".git" / ref).read_text(encoding="utf-8").strip()
        except OSError:
            return ""
    return head  # detached HEAD: the file contains the SHA itself


def runtime_commit_label(
    repo_root: Path | None = None, override: str | None = None
) -> str:
    """Short ``Commit: <sha>`` label for UI footers (``unknown`` if unset)."""
    sha = runtime_commit_sha(repo_root=repo_root, override=override)
    return f"Commit: {sha[:12]}" if sha else "Commit: unknown"


def ensure_directories() -> None:
    """Create data/docs directories if they do not exist.

    Safe to call repeatedly. Used at application startup so the app runs
    locally with no manual setup.
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
