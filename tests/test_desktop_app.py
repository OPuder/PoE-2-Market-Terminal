from __future__ import annotations

import sys
from types import SimpleNamespace

import desktop_app


class FakeResponse:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class FakeSocket:
    def __init__(self, *, occupied=False):
        self.occupied = occupied

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def bind(self, _address):
        if self.occupied:
            raise OSError("address already in use")


def install_shell_mocks(
    monkeypatch, tmp_path, *, occupied=False, health_ok=True, webview_error=None
):
    errors = []
    windows = []
    servers = []
    threads = []

    monkeypatch.setattr(
        desktop_app.Settings,
        "from_env",
        lambda: SimpleNamespace(data_dir=tmp_path),
    )
    monkeypatch.setattr(
        desktop_app.socket,
        "socket",
        lambda: FakeSocket(occupied=occupied),
    )
    monkeypatch.setattr(
        desktop_app, "_error", lambda title, message: errors.append((title, message))
    )
    monkeypatch.setattr(desktop_app.uvicorn, "Config", lambda *_args, **_kwargs: object())

    class FakeServer:
        def __init__(self, _config):
            self.started = False
            self.should_exit = False
            servers.append(self)

        def run(self):
            self.started = True

    class FakeThread:
        def __init__(self, *, target, daemon, name):
            self.target = target
            self.daemon = daemon
            self.name = name
            self.joined = False
            threads.append(self)

        def start(self):
            if self.name == "poe2-api":
                self.target()

        def join(self, timeout=None):
            self.joined = True
            self.timeout = timeout

        def is_alive(self):
            return not self.joined

    monkeypatch.setattr(desktop_app.uvicorn, "Server", FakeServer)
    monkeypatch.setattr(desktop_app.threading, "Thread", FakeThread)

    def fake_urlopen(*_args, **_kwargs):
        if not health_ok:
            raise OSError("not ready")
        return FakeResponse()

    def fake_webview_start():
        if webview_error:
            raise webview_error

    monkeypatch.setattr(desktop_app, "urlopen", fake_urlopen)

    fake_webview = SimpleNamespace(
        create_window=lambda *args, **kwargs: windows.append((args, kwargs)),
        start=fake_webview_start,
    )
    monkeypatch.setitem(sys.modules, "webview", fake_webview)
    monkeypatch.setattr(desktop_app, "run_hotkey_listener", lambda: None)

    return errors, windows, servers, threads


def test_desktop_main_starts_backend_and_window_then_shuts_backend_down(monkeypatch, tmp_path):
    errors, windows, servers, threads = install_shell_mocks(monkeypatch, tmp_path)

    result = desktop_app.main()

    assert result == 0
    assert errors == []
    assert len(windows) == 1
    assert windows[0][0][1] == desktop_app.URL
    assert servers[0].started is True
    assert servers[0].should_exit is True
    assert {thread.name for thread in threads} == {"poe2-api", "poe2-ingame-hotkey"}
    assert threads[0].joined is True


def test_desktop_main_reports_port_conflict_without_starting_backend(monkeypatch, tmp_path):
    errors, windows, servers, threads = install_shell_mocks(monkeypatch, tmp_path, occupied=True)

    result = desktop_app.main()

    assert result == 1
    assert "already using" in errors[0][1]
    assert windows == []
    assert servers == []
    assert threads == []


def test_desktop_main_stops_backend_when_health_check_never_succeeds(monkeypatch, tmp_path):
    errors, windows, servers, _threads = install_shell_mocks(monkeypatch, tmp_path, health_ok=False)
    clock = iter((0.0, 0.0, 31.0))
    monkeypatch.setattr(desktop_app.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(desktop_app.time, "sleep", lambda _seconds: None)

    result = desktop_app.main()

    assert result == 1
    assert "did not start" in errors[0][1]
    assert windows == []
    assert servers[0].should_exit is True


def test_desktop_main_reports_webview_start_failure_and_shuts_down(monkeypatch, tmp_path):
    errors, _windows, servers, threads = install_shell_mocks(
        monkeypatch, tmp_path, webview_error=RuntimeError("webview backend unavailable")
    )

    result = desktop_app.main()

    assert result == 1
    assert "Desktop window could not start" in errors[0][0]
    assert "webview backend unavailable" in errors[0][1]
    assert servers[0].should_exit is True
    assert threads[0].joined is True


def test_desktop_main_reports_missing_webview_runtime(monkeypatch, tmp_path):
    errors = []
    monkeypatch.setitem(sys.modules, "webview", None)
    monkeypatch.setattr(
        desktop_app, "_error", lambda title, message: errors.append((title, message))
    )

    result = desktop_app.main()

    assert result == 1
    assert "runtime is missing" in errors[0][1]


def test_desktop_smoke_test_starts_api_without_webview_or_hotkey(monkeypatch, tmp_path):
    errors, windows, servers, threads = install_shell_mocks(monkeypatch, tmp_path)
    monkeypatch.setattr(sys, "argv", ["poe2-market-terminal.exe", "--smoke-test"])
    monkeypatch.setitem(sys.modules, "webview", None)

    result = desktop_app.main()

    assert result == 0
    assert errors == []
    assert windows == []
    assert servers[0].started is True
    assert servers[0].should_exit is True
    assert [thread.name for thread in threads] == ["poe2-api"]
    assert threads[0].joined is True


def test_desktop_smoke_test_returns_failure_without_gui_when_api_never_starts(
    monkeypatch, tmp_path
):
    errors, windows, servers, threads = install_shell_mocks(
        monkeypatch, tmp_path, health_ok=False
    )
    monkeypatch.setattr(sys, "argv", ["poe2-market-terminal.exe", "--smoke-test"])
    clock = iter((0.0, 0.0, 31.0))
    monkeypatch.setattr(desktop_app.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(desktop_app.time, "sleep", lambda _seconds: None)

    result = desktop_app.main()

    assert result == 1
    assert errors == []
    assert windows == []
    assert servers[0].should_exit is True
    assert threads[0].joined is True
