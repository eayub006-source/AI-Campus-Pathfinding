"""UI states added by the redesign: theme, itinerary, and failure messages."""

from __future__ import annotations

import tomllib

from streamlit.testing.v1 import AppTest

import config
from components.route_planner import _itinerary_html
from components.sidebar import PAGES
from components.theme import stylesheet

APP = str(config.PROJECT_ROOT / "app.py")


def test_stylesheet_uses_the_config_palette() -> None:
    css = stylesheet()
    assert config.ACCENT_COLOR in css and config.CANVAS_COLOR in css
    assert "%(" not in css and "%%" not in css


def test_streamlit_theme_matches_config_palette() -> None:
    path = config.PROJECT_ROOT / ".streamlit" / "config.toml"
    theme = tomllib.loads(path.read_text(encoding="utf-8"))["theme"]
    assert theme["primaryColor"] == config.ACCENT_COLOR
    assert theme["backgroundColor"] == config.CANVAS_COLOR
    assert theme["textColor"] == config.INK_COLOR


def test_navigation_order_and_no_algorithm_lab() -> None:
    assert PAGES == [
        "Overview",
        "Explore Campus",
        "Plan a Route",
        "Recent Routes",
        "Environment Simulator",
        "Analytics",
        "About & Documentation",
    ]


def test_sidebar_holds_only_brand_navigation_and_environment() -> None:
    at = AppTest.from_file(APP, default_timeout=60).run()
    text = " ".join(item.value for item in [*at.sidebar.markdown, *at.sidebar.caption])
    assert "AI Campus Pathfinding" in text
    for removed in ("PAF-IAST", "COMP-212L", "History storage", "walkable locations"):
        assert removed not in text
    assert not at.sidebar.success and not at.sidebar.warning
    assert at.sidebar.checkbox[0].label == "Compact map labels"


def test_sidebar_reports_a_changed_environment() -> None:
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.session_state["env_blocked"] = [["main_gate", "transport_office"]]
    at.run()
    assert "1 blocked" in at.sidebar.warning[0].value


def test_institution_name_and_removed_notices_are_not_shown() -> None:
    at = AppTest.from_file(APP, default_timeout=60).run()
    for page in PAGES:
        at.radio[0].set_value(page).run()
        assert not at.exception
        groups = (at.main.markdown, at.main.caption, at.main.info, at.sidebar.markdown)
        text = " ".join(item.value for group in groups for item in group)
        charts = " ".join(c.proto.spec for c in at.get("plotly_chart"))
        for removed in (
            "paf-iast",
            "haripur",
            "khanpur",
            "comp-212l",
            "approximate campus layout",
            "commit:",
            "mit license",
            "lakeside edges",
            "all connections open",
        ):
            assert removed not in (text + charts).lower(), (page, removed)


def test_route_selection_survives_visiting_other_pages() -> None:
    """Regression: leaving the planner reset it to Main Gate -> Library."""
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.radio[0].set_value("Plan a Route").run()
    at.selectbox[0].set_value("boys_hostel")
    at.selectbox[1].set_value("cafeteria")
    at.selectbox[2].set_value("A*")
    at.button[0].click().run()

    at.radio[0].set_value("Environment Simulator").run()
    at.button[0].click().run()  # Block: recalculates the current route
    result = at.session_state["last_result"]
    assert (result.start, result.goal, result.algorithm) == (
        "boys_hostel",
        "cafeteria",
        "A*",
    )
    at.radio[0].set_value("Plan a Route").run()
    assert at.selectbox[0].value == "boys_hostel"
    assert at.selectbox[1].value == "cafeteria"


def test_planner_replays_the_search_without_saving_it() -> None:
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.radio[0].set_value("Plan a Route").run()
    at.selectbox[0].set_value("main_gate")
    at.selectbox[1].set_value("technology_park_fitp")
    at.selectbox[2].set_value("A*")
    at.button[0].click().run()
    at.session_state["planner_view"] = "How it was found"
    at.run()

    assert not at.exception
    assert at.slider[0].max == 16
    at.slider[0].set_value(1).run()
    text = " ".join(item.value for item in at.markdown)
    assert "Step 1 of 16: checking Main Gate" in text
    assert at.session_state["history"].count() == 1


def test_replay_explains_an_unreachable_destination() -> None:
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.session_state["env_blocked"] = [["main_gate", "transport_office"]]
    at.session_state["planner_view"] = "How it was found"
    at.radio[0].set_value("Plan a Route").run()
    at.selectbox[1].set_value("transport_office")
    at.button[0].click().run()
    assert not at.exception
    assert any("without finding the destination" in c.value for c in at.caption)


def test_explore_campus_sends_a_place_to_the_planner() -> None:
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.radio[0].set_value("Explore Campus").run()
    at.selectbox[0].set_value("cafeteria").run()
    [button] = [b for b in at.button if b.label == "Route to here"]
    button.click().run()
    assert at.radio[0].value == "Plan a Route"
    assert at.selectbox[1].value == "cafeteria"


def test_explore_campus_offers_no_route_to_the_lake() -> None:
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.radio[0].set_value("Explore Campus").run()
    at.selectbox[0].set_value("campus_lake").run()
    assert not at.exception
    assert not [b for b in at.button if b.label == "Route to here"]
    assert any("landmark only" in info.value for info in at.info)


def test_route_intelligence_works_without_history() -> None:
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.radio[0].set_value("Analytics").run()
    text = " ".join(item.value for item in at.markdown)
    assert "Route Intelligence" in text and "Lowest cost" in text


def test_about_page_states_counts_and_every_limitation() -> None:
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.radio[0].set_value("About & Documentation").run()
    assert not at.exception
    text = " ".join(item.value for item in [*at.markdown, *at.caption])
    for count, label in (
        (29, "Locations on the map"),
        (1, "Verified position"),
        (28, "Approximate positions"),
        (1, "Non-walkable landmark"),
    ):
        assert f"<div class='big'>{count}</div><p>{label}</p>" in text
    for phrase in (
        "real GPS positioning",
        "live pedestrian tracking",
        "real-time campus traffic",
        "officially surveyed navigation data",
        "building-level coordinates",
        "never routed through",
        "Congestion is simulated",
        "not recorded in Recent Routes",
        "treat it as public",
    ):
        assert phrase in text, phrase


def test_itinerary_lists_stops_in_order(real_map) -> None:
    html = _itinerary_html(real_map, ["main_gate", "admin_block"])
    assert html.index("Main Gate") < html.index("Administration Block")
    assert html.count("<li>") == 2
    assert html.count("Next leg costs") == 1


def test_unreachable_destination_explains_the_way_out() -> None:
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.session_state["env_blocked"] = [["main_gate", "transport_office"]]
    at.radio[0].set_value("Plan a Route").run()
    at.selectbox[0].set_value("main_gate")
    at.selectbox[1].set_value("transport_office")
    at.button[0].click().run()

    assert not at.exception
    assert any("unreachable" in error.value for error in at.error)
    simulator = [b for b in at.button if b.label == "Open the simulator"]
    assert len(simulator) == 1
    simulator[0].click().run()
    assert at.radio[0].value == "Environment Simulator"


def test_overview_history_failure_hides_technical_detail(monkeypatch) -> None:
    class _BrokenStore:
        def all(self):
            raise RuntimeError("could not connect to secret-host")

    monkeypatch.setattr(
        "services.route_history.create_history_store",
        lambda *args, **kwargs: _BrokenStore(),
    )
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    messages = [warning.value for warning in at.warning]
    assert any("Could not read route history" in text for text in messages)
    assert not any("secret-host" in text for text in messages)
