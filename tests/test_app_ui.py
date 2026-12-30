"""End-to-end UI tests for the Streamlit application using Streamlit AppTest.

These tests exercise the real ``app.py`` script: navigation, widget
interaction, route calculation, and environment changes.
"""

from __future__ import annotations

import json

from streamlit.delta_generator import DeltaGenerator
from streamlit.testing.v1 import AppTest

import config

APP = str(config.PROJECT_ROOT / "app.py")


def _new_app() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not at.exception, "application failed to boot"
    return at


def _go_to(at: AppTest, page: str) -> None:
    at.radio[0].set_value(page)
    at.run()
    assert not at.exception, f"error after navigating to {page}"


def _plan_route(
    at: AppTest,
    start: str,
    goal: str,
    algorithm: str = "Dijkstra",
) -> None:
    _go_to(at, "Route Planner")
    at.selectbox[0].set_value(start)
    at.selectbox[1].set_value(goal)
    at.selectbox[2].set_value(algorithm)
    at.run()
    at.button[0].click()  # Calculate Route
    at.run()
    assert not at.exception, "error while calculating a route"


def test_app_boots() -> None:
    at = _new_app()
    assert at.metric  # overview metrics rendered
    assert any(
        "Approximate Campus Layout" in (info.value or "")
        for info in at.info
    )


def test_app_boots_with_legacy_campus_map_api(monkeypatch) -> None:
    """Regression: startup must not require CampusMap.walkable_location_ids.

    The deployed app crashed with AttributeError when a newer app.py ran
    against a CampusMap class without that convenience method. Simulate the
    legacy API by deleting it; _init_state/sidebar/dashboard must fall back
    to is_walkable()/location attributes and still exclude the lake.
    """
    from core.campus_map import CampusMap

    monkeypatch.delattr(CampusMap, "walkable_location_ids")

    at = _new_app()
    assert at.metric  # overview rendered after sidebar/dashboard fallbacks
    assert at.session_state["start"] != "campus_lake"
    assert at.session_state["goal"] != "campus_lake"
    assert any(
        "Approximate Campus Layout" in (info.value or "")
        for info in at.info
    )


def test_route_planner_computes_route() -> None:
    at = _new_app()
    _plan_route(at, "main_gate", "technology_park_fitp", "Dijkstra")

    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Algorithm"] == "Dijkstra"
    assert metrics["Total cost"] == "1189.30"
    assert metrics["Edges"] == "6"
    assert int(metrics["Explored nodes"]) >= 1

    route_text = " ".join(m.value for m in at.markdown)
    assert "Main Gate" in route_text and "Technology Park" in route_text
    assert "Library" in route_text
    assert "Campus Lake" not in route_text


def test_route_planner_all_algorithms_run() -> None:
    at = _new_app()
    for algorithm in ("BFS", "Dijkstra", "A*"):
        _plan_route(at, "main_gate", "technology_park_fitp", algorithm)
        metrics = {m.label: m.value for m in at.metric}
        assert metrics["Algorithm"] == algorithm
        assert float(metrics["Total cost"]) > 0


def test_identical_start_and_destination() -> None:
    at = _new_app()
    _plan_route(at, "library", "library", "Dijkstra")
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Edges"] == "0"
    assert metrics["Total cost"] == "0.00"
    assert at.info  # an explanatory message is shown


def test_swap_button() -> None:
    at = _new_app()
    _go_to(at, "Route Planner")
    at.selectbox[0].set_value("main_gate")
    at.selectbox[1].set_value("library")
    at.run()
    at.button[1].click()  # Swap
    at.run()
    assert at.selectbox[0].value == "library"
    assert at.selectbox[1].value == "main_gate"


def test_environment_block_changes_route() -> None:
    at = _new_app()
    _plan_route(at, "main_gate", "technology_park_fitp", "Dijkstra")

    _go_to(at, "Environment Simulator")
    # The connection 'Smart Classroom Complex ↔ Library' is on the current route.
    at.selectbox[0].set_value("Smart Classroom Complex ↔ Library")
    at.run()
    at.button[0].click()  # Block
    at.run()
    assert not at.exception, "error after blocking a connection"

    # A route should still exist (rerouted) and the app should report a change.
    assert at.success or at.info


def test_environment_reset() -> None:
    at = _new_app()
    _go_to(at, "Environment Simulator")
    at.selectbox[0].set_value("Main Gate ↔ Administration Block")
    at.run()
    at.button[0].click()  # Block
    at.run()
    at.button[3].click()  # Reset environment
    at.run()
    assert not at.exception, "error after resetting the environment"
    assert not at.warning  # status returns to normal


def test_campus_map_page_loads() -> None:
    at = _new_app()
    _go_to(at, "Campus Map")
    assert "Campus Map" in " ".join(m.value for m in at.markdown)


def test_algorithm_lab_and_about_load() -> None:
    at = _new_app()
    _go_to(at, "Algorithm Lab")
    lab_text = " ".join(m.value for m in at.markdown)
    assert "Pseudocode" in lab_text
    # The worked example uses the PAF-IAST dataset, not the old sample map.
    assert "Business Incubation Center" in lab_text
    assert "Research Block" not in lab_text
    _go_to(at, "About & Documentation")
    assert not at.exception


def test_analytics_empty_state() -> None:
    at = _new_app()
    _go_to(at, "Analytics Dashboard")
    assert any("No route history" in (info.value or "") for info in at.info)


def test_analytics_shows_kpis_after_search() -> None:
    at = _new_app()
    _plan_route(at, "main_gate", "library", "Dijkstra")
    _go_to(at, "Analytics Dashboard")
    values = {metric.label: metric.value for metric in at.metric}
    assert values["Total searches"] == "1"
    assert values["Most used algorithm"] == "Dijkstra"
    assert values["Popular destination"] == "Library"


def test_route_history_empty_state() -> None:
    at = _new_app()
    _go_to(at, "Route History")
    assert any(
        "No route searches recorded" in (info.value or "")
        for info in at.info
    )


def test_route_history_shows_records_and_exports(monkeypatch) -> None:
    at = _new_app()
    _plan_route(at, "main_gate", "technology_park_fitp", "Dijkstra")

    # Streamlit's AppTest has no ``download_button`` collection in some
    # versions (e.g. 1.57 raises AttributeError), so capture the actual
    # download_button calls the page makes instead. This also verifies
    # the real export payloads rather than just the button labels.
    captured: list[dict] = []

    def _capture_download_button(
        self, label=None, data=None, file_name=None, mime=None, **kwargs
    ):
        captured.append(
            {
                "label": label,
                "data": data,
                "file_name": file_name,
                "mime": mime,
            }
        )
        return False

    monkeypatch.setattr(
        DeltaGenerator, "download_button", _capture_download_button
    )
    _go_to(at, "Route History")
    assert not at.exception

    assert len(at.dataframe) >= 1
    labels = [s.label for s in at.selectbox]
    assert any("Select a record" in label for label in labels)

    by_label = {call["label"]: call for call in captured}
    assert "Export CSV" in by_label
    assert "Export JSON" in by_label

    csv_call = by_label["Export CSV"]
    assert csv_call["file_name"] == "route_history.csv"
    assert csv_call["mime"] == "text/csv"
    csv_lines = str(csv_call["data"]).splitlines()
    assert csv_lines[0].startswith(
        "search_id,timestamp,algorithm,source,destination"
    )
    # CSV rows carry display names (the JSON export below carries ids).
    assert "Dijkstra" in csv_lines[1]
    assert "Main Gate" in csv_lines[1]
    assert "Faculty Innovation & Technology Park (FITP)" in csv_lines[1]

    json_call = by_label["Export JSON"]
    assert json_call["file_name"] == "route_history.json"
    assert json_call["mime"] == "application/json"
    payload = json.loads(json_call["data"])
    assert len(payload) == 1
    assert payload[0]["algorithm"] == "Dijkstra"
    assert payload[0]["source"] == "main_gate"
    assert payload[0]["destination"] == "technology_park_fitp"
    assert payload[0]["found"] is True


def test_route_history_clear_requires_confirmation() -> None:
    at = _new_app()
    _plan_route(at, "main_gate", "technology_park_fitp", "Dijkstra")
    _go_to(at, "Route History")

    clear_buttons = [b for b in at.button if b.label == "Clear history"]
    assert clear_buttons and clear_buttons[0].disabled

    confirm = [
        c for c in at.checkbox
        if c.label.startswith("Confirm deletion")
    ]
    assert confirm
    confirm[0].set_value(True)
    at.run()

    clear_buttons = [b for b in at.button if b.label == "Clear history"]
    clear_buttons[0].click()
    at.run()
    assert any(
        "No route searches recorded" in (info.value or "")
        for info in at.info
    )


def test_overview_quick_navigation() -> None:
    at = _new_app()
    plan_buttons = [b for b in at.button if "Plan a route" in b.label]
    assert plan_buttons
    plan_buttons[0].click()
    at.run()
    assert at.radio[0].value == "Route Planner"


def test_route_calculation_creates_history_record() -> None:
    at = _new_app()
    _plan_route(at, "main_gate", "technology_park_fitp", "Dijkstra")

    history = at.session_state["history"]
    assert history.count() == 1
    record = history.store.all()[0]
    assert record.algorithm == "Dijkstra"
    assert record.source_id == "main_gate"
    assert record.destination_id == "technology_park_fitp"
    assert record.found is True
    assert record.environment == {"blocked": [], "congested": []}


def test_compact_map_labels_toggle_loads_all_map_pages() -> None:
    at = _new_app()
    toggles = [c for c in at.checkbox if c.label == "Compact map labels"]
    assert toggles, "sidebar compact-labels toggle missing"
    assert toggles[0].value is False  # desktop full labels by default

    toggles[0].set_value(True)
    at.run()
    assert not at.exception

    # Every page that renders a map (or the visualizer) still loads.
    for page in (
        "Campus Map",
        "Route Planner",
        "Environment Simulator",
        "Algorithm Lab",
    ):
        _go_to(at, page)
    assert at.session_state["compact_map_labels"] is True


def test_footer_shows_runtime_commit_label() -> None:
    at = _new_app()
    assert any("Commit:" in (m.value or "") for m in at.markdown)


def test_history_pages_degrade_when_store_unavailable(monkeypatch) -> None:
    """A dead database must not break routing or crash the history pages."""

    class _BrokenStore:
        def add(self, record):
            raise RuntimeError("database unavailable")

        def all(self):
            raise RuntimeError("database unavailable")

        def clear(self):
            raise RuntimeError("database unavailable")

        def count(self):
            raise RuntimeError("database unavailable")

    monkeypatch.setattr(
        "services.route_history.create_history_store",
        lambda *args, **kwargs: _BrokenStore(),
    )
    at = _new_app()
    # Routing still works: recording failures never break compute_route.
    _plan_route(at, "main_gate", "library", "Dijkstra")
    assert at.session_state["last_result"].found

    _go_to(at, "Route History")
    assert any(
        "Could not read route history" in (e.value or "") for e in at.error
    )

    _go_to(at, "Analytics Dashboard")
    assert any("Could not load analytics" in (e.value or "") for e in at.error)


def test_route_planner_shows_directions() -> None:
    at = _new_app()
    _plan_route(at, "main_gate", "library", "Dijkstra")

    expanders = [e.label for e in at.expander]
    assert any("Step-by-step directions" in label for label in expanders)

    texts = " ".join((t.value or "") for t in at.text)
    assert "toward" in texts and "Library" in texts
    assert "Arrive at Library." in texts


def test_changing_destination_replans_automatically() -> None:
    at = _new_app()
    _plan_route(at, "main_gate", "library", "Dijkstra")
    assert at.session_state["last_result"].goal == "library"

    at.selectbox[1].set_value("cafeteria")
    at.run()
    assert not at.exception, "error after changing destination"

    result = at.session_state["last_result"]
    assert result.goal == "cafeteria"
    assert result.found and result.path[-1] == "cafeteria"
    assert any(
        "recalculated automatically" in (info.value or "") for info in at.info
    )


def test_changing_algorithm_replans_automatically() -> None:
    at = _new_app()
    _plan_route(at, "main_gate", "library", "Dijkstra")

    at.selectbox[2].set_value("A*")
    at.run()
    assert not at.exception, "error after changing algorithm"
    assert at.session_state["last_result"].algorithm == "A*"


def test_swap_replans_automatically() -> None:
    at = _new_app()
    _plan_route(at, "main_gate", "library", "Dijkstra")

    at.button[1].click()  # Swap start / destination
    at.run()
    assert not at.exception, "error after swapping endpoints"

    result = at.session_state["last_result"]
    assert result.start == "library"
    assert result.goal == "main_gate"
    assert result.found and result.path[-1] == "main_gate"


def test_blocked_leg_replans_when_returning_to_planner() -> None:
    """With simulator auto-recalc off, the planner must not show a blocked route."""
    at = _new_app()
    _plan_route(at, "main_gate", "technology_park_fitp", "Dijkstra")
    original_path = list(at.session_state["last_result"].path)

    from core.campus_map import CampusMap

    campus = CampusMap.from_json(config.CAMPUS_MAP_PATH)
    leg = next(
        (a, b)
        for a, b in zip(original_path, original_path[1:])
        if {campus.get_location(a).name, campus.get_location(b).name}
        == {"Smart Classroom Complex", "Library"}
    )
    name_a = campus.get_location(leg[0]).name
    name_b = campus.get_location(leg[1]).name
    labels = {f"{name_a} ↔ {name_b}", f"{name_b} ↔ {name_a}"}

    _go_to(at, "Environment Simulator")
    for checkbox in at.checkbox:
        if "Automatically recalculate" in (checkbox.label or ""):
            checkbox.set_value(False)
    at.run()
    matching = labels & set(at.selectbox[0].options)
    assert len(matching) == 1
    at.selectbox[0].set_value(next(iter(matching)))
    at.run()
    at.button[0].click()  # Block
    at.run()
    assert not at.exception, "error after blocking a connection"

    _go_to(at, "Route Planner")
    result = at.session_state["last_result"]
    travelled = {frozenset(pair) for pair in zip(result.path, result.path[1:])}
    assert frozenset(leg) not in travelled
    assert any(
        "recalculated automatically" in (info.value or "") for info in at.info
    )


def test_algorithm_lab_shows_heuristic_experiments() -> None:
    at = _new_app()
    _go_to(at, "Algorithm Lab")
    lab_text = " ".join(m.value for m in at.markdown)
    assert "Heuristic experiments" in lab_text
    assert "Manhattan" in lab_text


def test_planner_metric_reports_saved_history() -> None:
    at = _new_app()
    _plan_route(at, "main_gate", "library", "Dijkstra")
    history_metrics = [m for m in at.metric if (m.label or "") == "History"]
    assert history_metrics and history_metrics[0].value == "Saved"
    assert not any(
        "could not be saved" in (w.value or "") for w in at.warning
    )


def test_planner_warns_when_history_write_fails(monkeypatch) -> None:
    """Route still displays, but the UI must not claim it was saved."""

    class _FailingStore:
        def add(self, record):
            raise RuntimeError("database unavailable at secret-host")

        def all(self):
            raise RuntimeError("database unavailable at secret-host")

        def clear(self):
            raise RuntimeError("database unavailable at secret-host")

        def count(self):
            raise RuntimeError("database unavailable at secret-host")

    monkeypatch.setattr(
        "services.route_history.create_history_store",
        lambda *args, **kwargs: _FailingStore(),
    )
    at = _new_app()
    _plan_route(at, "main_gate", "library", "Dijkstra")

    result = at.session_state["last_result"]
    assert result.found and result.path[-1] == "library"
    assert at.session_state["last_history_status"] == "not_saved"
    assert any(
        "could not be saved" in (w.value or "") for w in at.warning
    )
    assert not any("secret-host" in (w.value or "") for w in at.warning)
    history_metrics = [m for m in at.metric if (m.label or "") == "History"]
    assert history_metrics and history_metrics[0].value == "Not saved"


def test_history_page_pagination() -> None:
    at = _new_app()
    history = at.session_state["history"]

    from core.models import RouteResult

    for i in range(26):
        history.record(
            RouteResult(
                algorithm="Dijkstra",
                start="main_gate",
                goal="library",
                found=True,
                path=["main_gate", "library"],
                total_cost=100.0 + i,
                edge_count=3,
                explored_nodes=10,
                execution_time_ms=0.1,
                message="ok",
            ),
            search_id=f"page-{i:02d}",
            timestamp=f"2026-12-27T10:{i:02d}:00+00:00",
        )

    _go_to(at, "Route History")
    # Default page size is 25, so 26 records span exactly two pages.
    captions = " ".join(c.value or "" for c in at.caption)
    assert "Page 1 of 2" in captions
    assert "26 record(s)" in captions

    next_buttons = [b for b in at.button if "Next page" in (b.label or "")]
    assert len(next_buttons) == 1
    next_buttons[0].click()
    at.run()
    assert not at.exception, "error after paging history"
    captions = " ".join(c.value or "" for c in at.caption)
    assert "Page 2 of 2" in captions
