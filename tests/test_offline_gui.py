import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication

from src.gui import race_selection


def test_offline_window_does_not_fetch_a_schedule(monkeypatch, tmp_path):
    monkeypatch.delenv("F1_RACE_REPLAY_OFFLINE", raising=False)
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setattr(
        race_selection, "get_race_weekends_by_year",
        lambda *_: (_ for _ in ()).throw(AssertionError("offline window fetched schedule")),
    )
    app = QApplication.instance() or QApplication([])
    window = race_selection.RaceSelectionWindow(offline_cache=True)

    assert window.offline_cache is True
    assert window.offline_checkbox.isChecked()
    assert not window.year_combo.isEnabled()
    assert not window.place_combo.isEnabled()
    assert window.schedule_tree.topLevelItemCount() == 1
    assert window.schedule_tree.topLevelItem(0).text(1) == "Offline mode"
    window.on_race_clicked(window.schedule_tree.topLevelItem(0), 0)

    window.close()
    app.processEvents()
