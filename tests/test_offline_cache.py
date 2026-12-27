from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from src import f1_data


def complete_session():
    return SimpleNamespace(
        laps=SimpleNamespace(pick_fastest=lambda: SimpleNamespace(
            get_telemetry=lambda: SimpleNamespace(empty=False, columns=["X", "Y", "Distance"])
        )),
        results=[object()],
        car_data={"1": [object()]},
        pos_data={"1": [object()]},
        weather_data=[object()],
        track_status=[object()],
    )


def test_validate_offline_session_accepts_complete_telemetry():
    session = complete_session()
    assert f1_data.validate_offline_session(session) is session


def test_validate_offline_session_reports_all_missing_components():
    session = SimpleNamespace(
        laps=[],
        results=[],
        car_data={},
        pos_data={},
        weather_data=[],
        track_status=[],
    )

    with pytest.raises(f1_data.IncompleteOfflineCacheError) as exc:
        f1_data.validate_offline_session(session)

    message = str(exc.value)
    assert "timing and lap data" in message
    assert "driver results" in message
    assert "car telemetry" in message
    assert "track positions" in message
    assert "weather" in message
    assert "track status" in message
    assert "No network request was made" in message


def test_offline_load_enables_fastf1_offline_before_loading(monkeypatch):
    calls = []
    session = complete_session()

    class Cache:
        @staticmethod
        def offline_mode(enabled):
            calls.append(("offline", enabled))

    fastf1 = SimpleNamespace(
        Cache=Cache,
        get_session=lambda year, round_number, session_type: (
            calls.append(("get_session", year, round_number, session_type)) or session
        ),
    )

    monkeypatch.setattr(f1_data, "fastf1", fastf1)
    session.load = lambda **kwargs: calls.append(("load", kwargs))

    loaded = f1_data.load_session(2026, 5, "R", offline_cache=True)

    assert loaded is session
    assert calls[0] == ("offline", True)
    assert calls[1] == ("get_session", 2026, 5, "R")
    assert calls[2] == ("load", {"telemetry": True, "weather": True})


def test_offline_load_explains_uncached_or_unavailable_session(monkeypatch):
    class Cache:
        @staticmethod
        def offline_mode(enabled):
            assert enabled

    def get_session(*args):
        raise RuntimeError("no cached response")

    monkeypatch.setattr(f1_data, "fastf1", SimpleNamespace(Cache=Cache, get_session=get_session))

    with pytest.raises(f1_data.IncompleteOfflineCacheError, match="no cached response"):
        f1_data.load_session(2026, 23, "R", offline_cache=True)


def test_offline_circuit_rotation_uses_default_when_multiviewer_data_is_missing(monkeypatch):
    monkeypatch.setenv("F1_RACE_REPLAY_OFFLINE", "1")

    class Session:
        def get_circuit_info(self):
            return None

    assert f1_data.get_circuit_rotation(Session()) == 0


def test_offline_circuit_rotation_does_not_hide_online_errors(monkeypatch):
    monkeypatch.delenv("F1_RACE_REPLAY_OFFLINE", raising=False)

    class Session:
        def get_circuit_info(self):
            raise RuntimeError("online lookup error")

    with pytest.raises(RuntimeError, match="online lookup error"):
        f1_data.get_circuit_rotation(Session())


def test_timeline_origin_is_utc_and_includes_first_frame_offset():
    session = SimpleNamespace(t0_date=datetime(2026, 6, 1, 12, 0, 0))

    assert f1_data._timeline_origin(session, 12.5) == "2026-06-01T12:00:12.500000+00:00"


def test_timeline_origin_preserves_aware_session_timezone():
    session = SimpleNamespace(
        t0_date=datetime(2026, 6, 1, 12, tzinfo=timezone.utc)
    )

    assert f1_data._timeline_origin(session, 1) == "2026-06-01T12:00:01+00:00"

def test_fastest_lap_merge_failure_stops_replay_before_processing():
    def broken_merge():
        raise KeyError("Date")

    session = complete_session()
    session.laps.pick_fastest = lambda: SimpleNamespace(get_telemetry=broken_merge)
    with pytest.raises(f1_data.IncompleteOfflineCacheError, match="fastest-lap telemetry.*Date"):
        f1_data.validate_offline_session(session)
    assert f1_data.validate_offline_session(session, "Q") is session


def test_old_computed_frames_are_rebuilt_only_for_radio(tmp_path, monkeypatch):
    import pickle
    from pathlib import Path

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(f1_data.sys, "argv", ["main.py"])
    monkeypatch.delenv("F1RADIO_FILE", raising=False)
    Path("computed_data").mkdir()
    old = {"frames": [{"t": 0}]}
    Path("computed_data/Test_race_telemetry.pkl").write_bytes(pickle.dumps(old))

    class Session:
        def __str__(self):
            return "Test"

        @property
        def drivers(self):
            raise RuntimeError("rebuilding")

    assert f1_data.get_race_telemetry(Session()) == old
    monkeypatch.setenv("F1RADIO_FILE", "markers.json")
    with pytest.raises(RuntimeError, match="rebuilding"):
        f1_data.get_race_telemetry(Session())
