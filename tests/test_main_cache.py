import pytest

main = pytest.importorskip("main")


def test_main_enables_cache_before_loading_session(monkeypatch):
    from src.gui import f1tv_login_dialog

    monkeypatch.delenv("F1_RACE_REPLAY_OFFLINE", raising=False)
    calls = []
    monkeypatch.setattr(main, "enable_cache", lambda: calls.append("enable_cache"))
    monkeypatch.setattr(f1tv_login_dialog, "needs_sign_in", lambda: False)
    monkeypatch.setattr(main, "load_session", lambda *args: calls.append("load_session"))

    main.main(2025, 2, session_type="Q")

    assert calls[:2] == ["enable_cache", "load_session"]


def test_main_offline_cache_skips_sign_in_and_forwards_offline_mode(monkeypatch):
    from src.gui import f1tv_login_dialog

    monkeypatch.delenv("F1_RACE_REPLAY_OFFLINE", raising=False)
    calls = []
    monkeypatch.setattr(main, "enable_cache", lambda: calls.append("enable_cache"))
    monkeypatch.setattr(
        f1tv_login_dialog, "needs_sign_in",
        lambda: (_ for _ in ()).throw(AssertionError("offline mode should not require F1TV login")),
    )

    def load(*args, **kwargs):
        calls.append((args, kwargs))
        return None

    monkeypatch.setattr(main, "load_session", load)
    with pytest.raises(SystemExit) as exc:
        main.main(2026, 5, session_type="R", offline_cache=True)

    assert calls[0] == "enable_cache"
    assert calls[1][1] == {"offline_cache": True}
    assert exc.value.code == 2
