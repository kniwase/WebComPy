"""Unit tests for the ``webcompy inspect pyexec`` CLI wiring."""

from typing import Any, cast

import pytest

from webcompy_cli._inspect import get_inspect_parser
from webcompy_cli._inspect_pyexec import PyexecUsageError, cmd_pyexec, resolve_code_source


def _parse(argv):
    parser = get_inspect_parser()
    return parser.parse_args(["pyexec", *argv])


def test_parser_single_shot_code():
    args = _parse(["print(2+2)"])

    assert args.code == "print(2+2)"
    assert args.file is None
    assert not args.repl
    assert args.repl_timeout == 300
    assert callable(args.func)


def test_parser_file_and_options():
    args = _parse(["--file", "./snippet.py", "--wait-for", "#app", "--repl-timeout", "60"])

    assert args.file == "./snippet.py"
    assert args.wait_for == "#app"
    assert args.repl_timeout == 60


def test_parser_repl_mode():
    args = _parse(["--repl"])

    assert args.repl
    assert args.code is None


def test_resolve_code_from_argument():
    code = resolve_code_source(_parse(["2+2"]))

    assert code == "2+2"


def test_resolve_code_none_in_repl():
    assert resolve_code_source(_parse(["--repl"])) is None


def test_resolve_code_conflicts_raise():
    with pytest.raises(PyexecUsageError) as exc_info:
        resolve_code_source(_parse(["2+2", "--file", "x.py"]))

    assert exc_info.value.code == 2


def test_resolve_code_repl_with_payload_raises():
    with pytest.raises(PyexecUsageError):
        resolve_code_source(_parse(["--repl", "2+2"]))


def test_resolve_code_missing_source_raises():
    with pytest.raises(PyexecUsageError):
        resolve_code_source(_parse([]))


def test_resolve_code_missing_file_raises():
    with pytest.raises(PyexecUsageError):
        resolve_code_source(_parse(["--file", "/nonexistent/nope.py"]))


def test_cmd_pyexec_checks_playwright_before_session(monkeypatch):
    import webcompy_cli._inspect as inspect_module

    def fail() -> None:
        raise SystemExit(1)

    monkeypatch.setattr(inspect_module, "_check_playwright", fail)

    with pytest.raises(SystemExit) as exc_info:
        cmd_pyexec(_parse(["1+1"]))

    assert exc_info.value.code == 1


def test_cmd_query_count_and_property_validation(monkeypatch, capsys):
    import json
    from types import SimpleNamespace

    import webcompy_cli._inspect as inspect_module

    class _FakeElement:
        def __init__(self, text: str) -> None:
            self._text = text

        def text_content(self) -> str:
            return self._text

        def inner_html(self) -> str:
            return f"<b>{self._text}</b>"

        def get_attribute(self, name: str) -> str | None:
            return f"{name}-val"

        def is_visible(self) -> bool:
            return True

    elements: list[_FakeElement] = []
    closed: list[bool] = []
    launched: list[bool] = []

    def _fake_launch(_url: str, _wait_for: str | None = None):
        launched.append(True)
        return (None, None, SimpleNamespace(query_selector_all=lambda _sel: list(elements)))

    monkeypatch.setattr(inspect_module, "_check_playwright", lambda: None)
    monkeypatch.setattr(inspect_module, "_launch_browser", _fake_launch)
    monkeypatch.setattr(inspect_module, "_close_browser", lambda _pw, _b, _p: closed.append(True))

    args = SimpleNamespace(url="http://localhost/", selector=".missing", property="count", wait_for=None)
    inspect_module.cmd_query(cast("Any", args))
    assert json.loads(capsys.readouterr().out) == {"results": [0]}

    elements.extend([_FakeElement("a"), _FakeElement("b")])
    inspect_module.cmd_query(cast("Any", args))
    assert json.loads(capsys.readouterr().out) == {"results": [2]}

    for prop, expected in (
        ("text", ["a", "b"]),
        ("html", ["<b>a</b>", "<b>b</b>"]),
        ("attr:data-id", ["data-id-val", "data-id-val"]),
        ("visible", [True, True]),
    ):
        inspect_module.cmd_query(
            cast("Any", SimpleNamespace(url="http://localhost/", selector=".item", property=prop, wait_for=None))
        )
        assert json.loads(capsys.readouterr().out) == {"results": expected}

    elements.clear()
    launches_before = len(launched)
    for bad_prop in ("bogus", "attr:"):
        with pytest.raises(SystemExit) as exc_info:
            inspect_module.cmd_query(
                cast(
                    "Any",
                    SimpleNamespace(url="http://localhost/", selector=".missing", property=bad_prop, wait_for=None),
                )
            )
        assert exc_info.value.code == 1
        err_payload = json.loads(capsys.readouterr().out)
        assert "Unknown property" in err_payload["error"]
    assert len(launched) == launches_before
    assert len(closed) == 6
