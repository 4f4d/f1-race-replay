from datetime import datetime, timezone
import json
from types import SimpleNamespace
from unittest.mock import Mock
import sys

import pytest

from src.interfaces.race_replay import F1RaceReplayWindow


class _Clip:
    def __init__(self, driver, time):
        self.driver = driver
        self.driver_number = 1
        self.lap = 3
        self.local_path = None
        self.time = time
        self.play = Mock()


class _Timeline:
    def __init__(self, clips, year=2026, race="Abu Dhabi Grand Prix", session_key=11436,
                 session_type="Race"):
        self.clips = clips
        self.year = year
        self.race = race
        self.session_key = session_key
        self.session_type = session_type

    def visible_at(self, when):
        return [clip for clip in self.clips if clip.when <= when]


def _window(timeline, origin="2026-12-06T12:00:00+00:00"):
    window = F1RaceReplayWindow.__new__(F1RaceReplayWindow)
    window.radio_session_info = {"year": 2026, "event_name": "Abu Dhabi Grand Prix"}
    window.session = SimpleNamespace(name="Race")
    window.timeline_origin = window._parse_timeline_origin(origin)
    window.radio_timeline = timeline
    window.radio_driver_filter = None
    window.frames = [{"t": 0.0}, {"t": 60.0}, {"t": 120.0}]
    window.n_frames = len(window.frames)
    window.frame_index = 0.0
    window._radio_visible_clips = []
    window._radio_status = ""
    return window


def test_radio_timeline_rejects_different_year_and_event():
    window = _window(_Timeline([]))
    assert "for 2025" in window._radio_timeline_match_error(_Timeline([], year=2025))
    assert "does not match" in window._radio_timeline_match_error(
        _Timeline([], race="Monza Grand Prix")
    )
    assert window._radio_timeline_match_error(
        _Timeline([], race="Abu Dhabi Grand Prix")
    ) is None
    assert "replay is Race" in window._radio_timeline_match_error(
        _Timeline([], session_type="Sprint")
    )
    assert "missing a season" in window._radio_timeline_match_error(
        _Timeline([], year=None)
    )


def test_frame_time_uses_explicit_utc_origin_and_does_not_estimate():
    early = _Clip("NOR", "00:00:30")
    early.when = datetime(2026, 12, 6, 12, 0, 30, tzinfo=timezone.utc)
    later = _Clip("VER", "00:01:30")
    later.when = datetime(2026, 12, 6, 12, 1, 30, tzinfo=timezone.utc)
    window = _window(_Timeline([early, later]))
    window._radio_clips_at_frame()
    assert window._radio_visible_clips == []
    window.frame_index = 1
    window._radio_clips_at_frame()
    assert window._radio_visible_clips == [early]
    window.frame_index = 2
    window._radio_clips_at_frame()
    assert window._radio_visible_clips == [early, later]

    missing_origin = _window(_Timeline([early]), origin=None)
    missing_origin._radio_clips_at_frame()
    assert missing_origin._radio_visible_clips == []


def test_driver_filter_and_manual_play_are_scoped_to_visible_clips():
    early = _Clip("NOR", "00:00:30")
    early.when = datetime(2026, 12, 6, 12, 0, 30, tzinfo=timezone.utc)
    later = _Clip("VER", "00:01:30")
    later.when = datetime(2026, 12, 6, 12, 1, 30, tzinfo=timezone.utc)
    window = _window(_Timeline([early, later]))
    window.frame_index = 1
    window.radio_driver_filter = "NOR"
    window.radio_visible = True
    window._play_latest_radio_clip()
    early.play.assert_called_once_with(block=False)
    later.play.assert_not_called()

    window.radio_visible = False
    window.radio_driver_filter = None
    window.frame_index = 2
    window._play_latest_radio_clip()
    later.play.assert_not_called()


def test_local_file_load_is_optional_and_validates_session(monkeypatch, tmp_path):
    class RadioTimeline:
        @classmethod
        def from_file(cls, path):
            assert path == str(tmp_path / "radio.json")
            return _Timeline([])

    monkeypatch.setitem(
        sys.modules,
        "f1radio.replay",
        SimpleNamespace(RadioTimeline=RadioTimeline),
    )
    monkeypatch.setenv("F1RADIO_FILE", str(tmp_path / "radio.json"))
    (tmp_path / "radio.json").write_text("{}")

    window = _window(_Timeline([]))
    window.radio_timeline = None
    window.radio_session_info = {"year": 2026, "event_name": "Abu Dhabi Grand Prix"}
    window._load_radio_timeline()
    assert window.radio_timeline is not None
    assert "Abu Dhabi Grand Prix" in window._radio_status


def test_missing_file_does_not_load_or_request_network(monkeypatch):
    monkeypatch.setenv("F1RADIO_FILE", "/definitely/missing/radio.json")
    window = _window(None)
    window.radio_timeline = None
    window._load_radio_timeline()
    assert window.radio_timeline is None
    assert window._radio_status == "Radio file not found"


def test_naive_origin_is_not_accepted():
    assert F1RaceReplayWindow._parse_timeline_origin("2026-12-06T12:00:00") is None
    assert F1RaceReplayWindow._parse_timeline_origin("2026-12-06T12:00:00Z") == datetime(
        2026, 12, 6, 12, 0, tzinfo=timezone.utc
    )


def test_real_radio_timeline_file_is_offline_and_rewind_safe(tmp_path):
    radio_replay = pytest.importorskip("f1radio.replay")
    source = tmp_path / "radio.json"
    source.write_text(json.dumps({
        "year": 2026,
        "race": "Abu Dhabi Grand Prix",
        "session_type": "Race",
        "session_key": 11436,
        "clips": [
            {"driver": "NOR", "driver_number": 1, "lap": 1,
             "date": "2026-12-06T12:00:30+00:00", "time": "00:00:30"},
            {"driver": "VER", "driver_number": 3, "lap": 2,
             "date": "2026-12-06T12:01:30+00:00", "time": "00:01:30"},
        ],
    }), encoding="utf-8")
    timeline = radio_replay.RadioTimeline.from_file(source)
    window = _window(timeline)
    assert window._radio_timeline_match_error(timeline) is None
    window.frame_index = 2
    window._radio_clips_at_frame()
    assert [clip.driver for clip in window._radio_visible_clips] == ["NOR", "VER"]
    window.frame_index = 1
    window._radio_clips_at_frame()
    assert [clip.driver for clip in window._radio_visible_clips] == ["NOR"]


def test_panel_is_loaded_on_demand_and_restart_hides_future_clips(monkeypatch):
    import arcade

    clip = _Clip("ABC", "00:00:10")
    clip.when = datetime(2026, 12, 6, 12, 0, 10, tzinfo=timezone.utc)
    window = _window(None)
    window.radio_visible = False
    window.paused = True
    window.playback_speed = 256

    def load():
        window.radio_timeline = _Timeline([clip])

    loader = Mock(side_effect=load)
    monkeypatch.setattr(window, "_load_radio_timeline", loader)
    window.on_key_press(arcade.key.ENTER, 0)
    loader.assert_not_called()
    window.on_key_press(arcade.key.T, 0)
    window.frame_index = 2
    window.on_key_press(arcade.key.M, 0)
    assert window.radio_driver_filter == "ABC"
    window.on_key_press(arcade.key.ENTER, 0)
    clip.play.assert_called_once_with(block=False)
    window.frame_index = -0.5
    window.on_key_press(arcade.key.ENTER, 0)
    assert window._radio_visible_clips == []
    window.on_key_press(arcade.key.T, 0)
    window.on_key_press(arcade.key.T, 0)
    loader.assert_called_once()
    assert window.paused and window.playback_speed == 256


def test_panel_stays_in_left_margin_and_reuses_text_layout(monkeypatch):
    import arcade

    panel, text = Mock(), Mock()
    monkeypatch.setattr(arcade, "draw_lrbt_rectangle_filled", panel)
    monkeypatch.setattr(arcade, "Text", text)
    window = SimpleNamespace(
        height=720, radio_visible=True, radio_timeline=None, _radio_top=404,
        _radio_status="Radio file is for another session. Check the date and the session label.",
    )
    F1RaceReplayWindow._draw_radio_panel(window)
    left, right, bottom, top, _ = panel.call_args.args
    assert 0 <= left < right <= 340
    assert 0 < bottom < top <= window.height - 300
    created = text.call_count
    assert created > 1
    for call in text.call_args_list:
        _, x, y, *_ = call.args
        assert left < x < right and bottom < y < top
    F1RaceReplayWindow._draw_radio_panel(window)
    assert text.call_count == created
