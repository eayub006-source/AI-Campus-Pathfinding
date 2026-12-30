"""UI states added by the redesign: theme, itinerary, and failure messages."""

from __future__ import annotations

import tomllib

from streamlit.testing.v1 import AppTest

import config
from components.route_planner import _itinerary_html
from components.sidebar import PAGE_ICONS, PAGES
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


def test_every_page_has_a_navigation_icon() -> None:
    assert set(PAGE_ICONS) == set(PAGES)


def test_itinerary_lists_stops_in_order(real_map) -> None:
    html = _itinerary_html(real_map, ["main_gate", "admin_block"])
    assert html.index("Main Gate") < html.index("Administration Block")
    assert html.count("<li>") == 2
    assert html.count("Next leg costs") == 1


def test_unreachable_destination_explains_the_way_out() -> None:
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.session_state["env_blocked"] = [["main_gate", "transport_office"]]
    at.radio[0].set_value("Route Planner").run()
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
