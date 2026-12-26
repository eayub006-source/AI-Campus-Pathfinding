"""Tests for the comparison engine and the exploration order used to visualize it."""

import pytest

import config
from algorithms import available_algorithms, create_pathfinder
from analysis.comparison import ComparisonEngine
from core.campus_map import CampusMap



@pytest.fixture
def campus():
    return CampusMap.from_json(config.CAMPUS_MAP_PATH)


def compare(campus, start, goal):
    return ComparisonEngine(campus).run(start, goal).set_index("Algorithm")


def two_ids(campus):
    ids = campus.walkable_location_ids()
    return ids[0], ids[-1]


def test_one_row_per_algorithm_and_same_weighted_cost(campus):
    table = compare(campus, *two_ids(campus))
    assert list(table.index) == available_algorithms()
    assert table["Found"].all()
    assert table.loc["Dijkstra", "Path cost"] == table.loc["A*", "Path cost"]
    assert table.loc["BFS", "Path length"] <= table.loc["Dijkstra", "Path length"]


def test_blocked_roads_give_no_route(campus):
    start, goal = two_ids(campus)
    for neighbor, _ in list(campus.neighbors(start)):
        campus.block_connection(start, neighbor)
    assert not compare(campus, start, goal)["Found"].any()


def test_congestion_changes_the_cost(campus):
    start, goal = two_ids(campus)
    before = compare(campus, start, goal).loc["Dijkstra", "Path cost"]
    for neighbor, cost in list(campus.neighbors(start)):
        campus.set_edge_cost(start, neighbor, cost * 3)
    after = compare(campus, start, goal).loc["Dijkstra", "Path cost"]
    assert after > before


def test_same_start_and_destination(campus):
    start, _ = two_ids(campus)
    table = compare(campus, start, start)
    assert (table["Path cost"] == 0).all()
    assert (table["Path length"] == 0).all()


def test_unknown_location_is_rejected(campus):
    with pytest.raises(ValueError):
        ComparisonEngine(campus).run("nowhere", two_ids(campus)[0])


@pytest.mark.parametrize("name", available_algorithms())
def test_explored_order_runs_from_start_to_goal(campus, name):
    start, goal = two_ids(campus)
    finder = create_pathfinder(name, campus)
    result = finder.find_path(start, goal)
    assert len(finder.explored_order) == result.explored_nodes
    assert finder.explored_order[0] == start
    assert finder.explored_order[-1] == goal
