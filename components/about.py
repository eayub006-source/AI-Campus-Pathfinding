"""About & Documentation page."""

from __future__ import annotations

import streamlit as st

import config
from components.ui import confidence_summary, page_header
from core.campus_map import CampusMap


def render_about(campus_map: CampusMap) -> None:
    page_header(
        "About & Documentation",
        "Project details, scope, and where to read more.",
    )

    st.markdown(
        "**PAF-IAST Campus Pathfinding & Dynamic Route Optimizer** is a "
        "semester project for **COMP-212L — Programming for AI Lab** at the "
        "Pak-Austria Fachhochschule: Institute of Applied Sciences and "
        "Technology (PAF-IAST), School of Computing Sciences. The dataset "
        "models the Mang, Khanpur Road campus in Haripur, Khyber Pakhtunkhwa."
    )

    st.subheader("Scope & disclaimer — approximate layout")
    st.markdown(
        "- The PAF-IAST layout is **approximate**: no public source publishes "
        "building-level coordinates or a walkable-path map for the campus, so "
        "positions are inferred from official facility descriptions and "
        "anchored to the campus coordinate and Mang Lake. See "
        "`docs/CAMPUS_DATA.md`.\n"
        "- Every location and connection carries a `confidence` flag. Only "
        "Campus Lake is `verified` (independent map evidence); all building "
        "positions and paths are `approximate`.\n"
        "- Campus Lake is a **non-walkable landmark**: it is drawn on the map "
        "but never used as a route endpoint and never routed through.\n"
        "- The application does **not** provide real GPS positioning, live "
        "pedestrian tracking, real-time campus traffic, or officially surveyed "
        "navigation data.\n"
        "- Congestion is simulated by raising an edge's cost; blocked "
        "connections are excluded from routing. Costs are approximate metres.\n"
        "- Algorithm Lab comparisons and step-by-step visualizations are "
        "educational only; they are not recorded in Route History or Analytics."
    )
    st.caption(confidence_summary(campus_map))

    st.subheader("Technology stack")
    st.markdown(
        "- **Language:** Python 3.10+\n"
        "- **Interface:** Streamlit\n"
        "- **Data:** Pandas, JSON, CSV, SQLite\n"
        "- **Visualization:** Plotly, Matplotlib\n"
        "- **Algorithms:** custom BFS, Dijkstra, and A* using `heapq`\n"
        "- **Testing:** pytest\n"
        "- **Version control:** Git + GitHub"
    )

    st.subheader("Architecture")
    st.markdown(
        "The UI (`components/`) calls the service layer "
        "(`services/route_service.py`), which uses the domain model "
        "(`core/campus_map.py`, `core/environment.py`) and the UI-free "
        "algorithms (`algorithms/`). `app.py` contains only navigation and "
        "dispatch. See `docs/ARCHITECTURE.md` for details."
    )

    st.subheader("Documentation")
    st.markdown(
        "- `README.md` — overview, installation, and usage\n"
        "- `docs/CAMPUS_DATA.md` — PAF-IAST dataset provenance, confidence "
        "flags, and how to regenerate/validate it\n"
        "- `docs/ARCHITECTURE.md` — modules and responsibilities\n"
        "- `docs/ALGORITHMS.md` — pseudocode, complexity, and the A* heuristic\n"
        "- `docs/DEVELOPMENT.md` — setup, data schema, and testing\n"
        "- `docs/CHANGELOG.md` — change history"
    )

    st.subheader("License")
    st.markdown(
        "Released under the **MIT License** (see `LICENSE`). The repository is "
        "private for academic use."
    )

    st.caption(f"Application title: {config.APP_TITLE}")
