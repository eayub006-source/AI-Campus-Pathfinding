"""About & Documentation page: project information and technical reference."""

from __future__ import annotations

import streamlit as st

import config
from components.technical_docs import render_technical_docs
from components.ui import info_cards, page_header, section_header
from core.campus_map import CampusMap

OBJECTIVES = [
    (
        "map",
        "Model the campus",
        "A graph of named places and walkable connections, "
        "each marked with how certain its position is.",
    ),
    (
        "route",
        "Three algorithms",
        "BFS, Dijkstra, and A* as independent, testable modules.",
    ),
    ("tune", "React to change", "Block or congest connections and recompute routes."),
    (
        "compare_arrows",
        "Compare fairly",
        "Run the algorithms on the same scenario and explain the differences.",
    ),
    ("history", "Keep a record", "Save requests and results for later analysis."),
    (
        "verified_user",
        "Handle errors",
        "Validate input and deal with edge cases without crashing.",
    ),
]

#: Only technologies the repository actually uses.
TECHNOLOGIES = [
    ("code", "Python 3.11", "Application, algorithms (using heapq), and tests"),
    ("web", "Streamlit", "Pages, controls, and session state"),
    ("map", "Plotly", "Interactive campus map and charts"),
    ("draw", "Matplotlib", "Step-by-step search walkthrough"),
    ("table_chart", "Pandas", "Tables, analytics, and CSV export"),
    ("hard_drive", "SQLite", "Default storage for route history"),
    ("cloud", "PostgreSQL", "Optional storage, through psycopg2"),
    ("data_object", "JSON and CSV", "Campus map file and history exports"),
    ("task_alt", "pytest", "Automated tests, including the interface"),
    ("published_with_changes", "GitHub Actions", "Lint, security, and test checks"),
    ("deployed_code", "Docker", "Container image for deployment"),
    ("account_tree", "Git and GitHub", "Version control and code review"),
]


def _group(title: str, subtitle: str = "") -> None:
    st.markdown(f"<h2 class='group-title'>{title}</h2>", unsafe_allow_html=True)
    if subtitle:
        st.markdown(f"<p class='page-sub'>{subtitle}</p>", unsafe_allow_html=True)


def render_about(campus_map: CampusMap) -> None:
    page_header(
        "About & Documentation",
        "What the application does, where its data comes from, and how it works.",
    )
    _render_overview()
    _render_campus_data(campus_map)
    _group("Technology Stack")
    info_cards(TECHNOLOGIES, per_row=4)
    _group("Technical Documentation", "Optional reference for how it works inside.")
    with st.container(key="card_about_docs"):
        render_technical_docs(campus_map)
    _render_limitations()


def _render_overview() -> None:
    _group("Project Overview")
    with st.container(key="card_about_overview"):
        st.markdown(
            f"**{config.APP_TITLE}** finds, shows, and compares walking routes "
            "across the PAF-IAST campus in Haripur, and recalculates them when "
            "walkways are blocked or congested."
        )
        st.caption(
            "A semester project for COMP-212L, Programming for AI Lab, at the "
            "Pak-Austria Fachhochschule: Institute of Applied Sciences and "
            "Technology (PAF-IAST), School of Computing Sciences. The dataset "
            "models the Mang, Khanpur Road campus in Haripur, Khyber Pakhtunkhwa."
        )
    info_cards(OBJECTIVES)


def _render_campus_data(campus_map: CampusMap) -> None:
    locations = campus_map.sorted_locations()
    verified = sum(loc.confidence == config.CONFIDENCE_VERIFIED for loc in locations)
    approximate = sum(
        loc.confidence == config.CONFIDENCE_APPROXIMATE for loc in locations
    )
    landmarks = sum(not loc.walkable for loc in locations)
    routable = sum(
        campus_map.is_walkable(conn.source) and campus_map.is_walkable(conn.destination)
        for conn in campus_map.connections
    )

    _group("Campus Data & Accuracy")
    figures = [
        (len(locations), "Locations on the map"),
        (verified, "Verified position"),
        (approximate, "Approximate positions"),
        (landmarks, "Non-walkable landmark"),
    ]
    tiles = "".join(
        f"<div><div class='big'>{value}</div><p>{label}</p></div>"
        for value, label in figures
    )
    st.markdown(f"<div class='algo stats cols-4'>{tiles}</div>", unsafe_allow_html=True)
    info_cards(
        [
            (
                "verified",
                "Verified",
                "Backed by independent map evidence. Only Campus Lake qualifies.",
            ),
            (
                "help_center",
                "Approximate",
                "The place exists, but its position and "
                "paths are inferred from official facility descriptions, anchored to "
                "the campus coordinate and Mang Lake.",
            ),
            (
                "water",
                "Campus Lake",
                "A non-walkable landmark. It is drawn on the map "
                "but is never a start or destination, and never routed through.",
            ),
            (
                "timeline",
                "Connections",
                f"{campus_map.connection_count} connections, "
                f"{routable} of them walkable. The rest touch the lake and are drawn "
                "for context only. All are approximate.",
            ),
            (
                "straighten",
                "Costs",
                "Approximate metres: the straight-line distance "
                "raised by a small detour factor. They are not timed walks.",
            ),
            (
                "fact_check",
                "Traceable",
                "Every location and connection carries a confidence flag. Sources "
                "and method are in docs/CAMPUS_DATA.md.",
            ),
        ]
    )


def _render_limitations() -> None:
    _group("Limitations & Disclaimer")
    with st.container(key="card_about_limits"):
        col_data, col_app = st.columns(2, gap="large")
        with col_data:
            section_header("Campus data")
            st.markdown(
                "- The layout is **approximate**, not surveyed. No public source "
                "publishes building-level coordinates or a walkable-path map for "
                "the campus.\n"
                "- Expect tens of metres of error for individual buildings.\n"
                "- Paths are inferred pedestrian links, not a surveyed network.\n"
                "- There is **no** real GPS positioning, live pedestrian tracking, "
                "real-time campus traffic, or officially surveyed navigation data.\n"
                "- There is no indoor or multi-floor routing, and no opening hours "
                "or accessibility information."
            )
        with col_app:
            section_header("Application")
            st.markdown(
                "- Congestion is simulated by raising a connection's cost. Blocked "
                "connections are excluded from routing.\n"
                "- Execution times are small and noisy. They are indicative, not "
                "rigorous benchmarks.\n"
                "- Algorithm comparisons and step-by-step replays are educational "
                "only. They are not recorded in Recent Routes or in the history "
                "charts.\n"
                "- There are no user accounts. Anyone who can open the app can view, "
                "filter, export, and clear the shared route history, so treat it as "
                "public.\n"
                "- With the default SQLite storage, history can be lost when a "
                "hosted app is redeployed."
            )
    st.caption(
        "Released under the MIT License (see `LICENSE`). The repository is intended "
        "to be private for academic use. Overview and setup: `README.md`. Change "
        "history: `docs/CHANGELOG.md`."
    )
