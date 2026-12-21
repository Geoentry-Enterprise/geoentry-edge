import pytest

from proximity_events.domain.services import ProximityEventService as S


@pytest.mark.parametrize("t", ["enter", "ENTER", " Exit ", "stay"])
def test_validate_accepts_any_case(t):
    assert S.validate_event_data("d", "l", "Casa", t, 10.0, -12.0, -77.0)


@pytest.mark.parametrize("t", ["", None, "arrive", "enters"])
def test_validate_rejects_unknown_types(t):
    assert not S.validate_event_data("d", "l", "Casa", t, 10.0, -12.0, -77.0)


def test_validate_rejects_bad_coordinates():
    assert not S.validate_event_data("d", "l", "Casa", "enter", 10.0, 95.0, -77.0)
    assert not S.validate_event_data("d", "l", "Casa", "enter", -1.0, -12.0, -77.0)


def test_determine_event_type_is_lowercase():
    assert S.determine_event_type(50, 100) == "enter"
    assert S.determine_event_type(150, 100) == "exit"
    assert S.determine_event_type(50, 100, previous_distance=150) == "enter"
    assert S.determine_event_type(150, 100, previous_distance=50) == "exit"
    assert S.determine_event_type(50, 100, previous_distance=60) == "stay"
