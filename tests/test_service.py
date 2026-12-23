import tempfile
from pathlib import Path

import pytest

from app.graph import Graph
from app.nlu import analyze
from app.service import AmbulanceService
from app.store import CaseStore
from app.errors import ConflictError, ForbiddenError


def make_fixture():
    nodes = {
        0: (10.0, 106.0),
        1: (10.01, 106.01),
        2: (10.02, 106.02),
    }
    edges = [
        (0, 1, 1000, 30),
        (1, 0, 1000, 30),
        (1, 2, 1000, 30),
        (2, 1, 1000, 30),
        (0, 2, 1500, 30),
        (2, 0, 1500, 30),
    ]
    graph = Graph(nodes, edges)
    graph.source = "test"
    ambulances = [
        {"id": "AMB-1", "home": 0, "node": 0, "pos": nodes[0], "status": "free", "case": None},
    ]
    hospitals = [
        {"id": 0, "name": "Tim mach", "sp": ["Tim mach", "Khac"], "beds": 1, "node": 2},
    ]
    temp = tempfile.TemporaryDirectory()
    store = CaseStore(Path(temp.name) / "test.db")
    return graph, ambulances, hospitals, store, temp


def test_nlu_uses_real_description_classification():
    result = analyze("Người bệnh đau ngực, khó thở và bất tỉnh")
    assert result["type"] == "Tim mạch"
    assert result["sev"] == 3


def test_dispatch_and_terminal_status_release_resources():
    graph, ambulances, hospitals, store, temp = make_fixture()
    service = AmbulanceService(graph, ambulances, hospitals, store)
    case = store.create_case(
        10.02,
        106.02,
        "Người bệnh đau ngực",
        analyze("Người bệnh đau ngực"),
    )

    dispatched = service.dispatch(case["id"], "AMB-1", 0)
    assert dispatched["stage"] == "assigned"
    assert ambulances[0]["status"] == "busy"
    assert hospitals[0]["beds"] == 0

    for stage in ("accepted", "en_route", "arrived", "transporting", "completed"):
        dispatched = service.update_status(case["id"], stage, "AMB-1")
    assert dispatched["stage"] == "completed"
    assert ambulances[0]["status"] == "free"
    assert hospitals[0]["beds"] == 1
    temp.cleanup()


def test_dispatch_rejects_second_assignment_and_wrong_driver():
    graph, ambulances, hospitals, store, temp = make_fixture()
    service = AmbulanceService(graph, ambulances, hospitals, store)
    case = store.create_case(
        10.02,
        106.02,
        "Bệnh nhân khó thở",
        analyze("Bệnh nhân khó thở"),
    )
    service.dispatch(case["id"], "AMB-1", 0)

    with pytest.raises(ConflictError) as dispatch_error:
        service.dispatch(case["id"], "AMB-1", 0)
    assert "khong con o trang thai cho" in str(dispatch_error.value).lower()

    with pytest.raises(ForbiddenError) as driver_error:
        service.update_status(case["id"], "accepted", "AMB-2")
    assert "khong duoc gan" in str(driver_error.value).lower()
    temp.cleanup()
