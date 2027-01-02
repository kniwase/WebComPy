from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

CLI_DOC = Path(__file__).parent.parent.parent / "docs_app" / "documents" / "server_cli_reference.md"
_FLAG_RE = re.compile(r"(?<!-)--[a-z][a-z0-9-]*")
_TOP_SUBCOMMAND_ROW_RE = re.compile(r"^\|\s*`(?:python -m )?webcompy ([a-z][a-z0-9-]*)`\s*\|", re.MULTILINE)
_INSPECT_SUBCOMMAND_ROW_RE = re.compile(r"^\|\s*`([a-z][a-z0-9-]*)`\s*\|\s*(?:—|`[^|]+`)\s*\|", re.MULTILINE)
_INSPECT_SUBHEADING_RE = re.compile(r"^### .*`([a-z][a-z0-9-]*)`$", re.MULTILINE)
_SUBCOMMANDS_RE = re.compile(r"\{([a-z][a-z0-9,-]+)\}")


def _cli_help(*args: str) -> str:
    proc = subprocess.run(
        [sys.executable, "-m", "webcompy", *args, "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"webcompy {' '.join(args)} --help failed:\n{proc.stdout}\n{proc.stderr}"
    return proc.stdout


def _subcommands(help_text: str) -> list[str]:
    match = _SUBCOMMANDS_RE.search(help_text)
    assert match is not None, f"No subcommand list in help output:\n{help_text}"
    return match.group(1).split(",")


def _long_flags(help_text: str) -> set[str]:
    options_section = help_text.split("\noptions:", 1)[-1]
    return set(_FLAG_RE.findall(options_section))


pytestmark = pytest.mark.spec("INV-DOCSTR-007")


def test_documented_top_level_subcommands_match_parser() -> None:
    text = CLI_DOC.read_text(encoding="utf-8")
    parser_subcommands = set(_subcommands(_cli_help()))
    doc_subcommands = set(_TOP_SUBCOMMAND_ROW_RE.findall(text))
    assert doc_subcommands == parser_subcommands


def test_documented_inspect_subcommands_match_parser() -> None:
    text = CLI_DOC.read_text(encoding="utf-8")
    inspect_section = text.split("## Inspect subcommands", 1)[1].split("## Exit codes", 1)[0]
    parser_subcommands = set(_subcommands(_cli_help("inspect")))
    doc_subcommands = set(_INSPECT_SUBCOMMAND_ROW_RE.findall(inspect_section)) | set(
        _INSPECT_SUBHEADING_RE.findall(inspect_section)
    )
    assert doc_subcommands == parser_subcommands


def test_documented_flags_match_parsers() -> None:
    text = CLI_DOC.read_text(encoding="utf-8")
    main_subcommands = _subcommands(_cli_help())
    inspect_subcommands = _subcommands(_cli_help("inspect"))

    main_flags_by_subcommand = {name: _long_flags(_cli_help(name)) for name in main_subcommands if name != "inspect"}
    inspect_flags_by_subcommand = {name: _long_flags(_cli_help("inspect", name)) for name in inspect_subcommands}

    all_parser_flags: set[str] = set()
    for flags in [*main_flags_by_subcommand.values(), *inspect_flags_by_subcommand.values()]:
        all_parser_flags.update(flags)

    doc_flags = set(_FLAG_RE.findall(text))
    assert doc_flags <= all_parser_flags | {"--help"}
    assert (all_parser_flags - {"--help"}) <= doc_flags

    run_section = text.split("### `run`", 1)[1].split("### `start`", 1)[0]
    start_section = text.split("### `start`", 1)[1].split("### `generate`", 1)[0]
    generate_section = text.split("### `generate`", 1)[1].split("### `init`", 1)[0]
    init_section = text.split("### `init`", 1)[1].split("### `prebuild`", 1)[0]
    prebuild_section = text.split("### `prebuild`", 1)[1].split("### `lock`", 1)[0]
    lock_section = text.split("### `lock`", 1)[1].split("## Inspect subcommands", 1)[0]
    inspect_section = text.split("## Inspect subcommands", 1)[1].split("## Exit codes", 1)[0]

    assert (set(_FLAG_RE.findall(run_section)) - {"--help"}) == (main_flags_by_subcommand["run"] - {"--help"})
    assert (set(_FLAG_RE.findall(start_section)) - {"--help"}) == (main_flags_by_subcommand["start"] - {"--help"})
    assert (set(_FLAG_RE.findall(generate_section)) - {"--help"}) == (main_flags_by_subcommand["generate"] - {"--help"})
    assert (set(_FLAG_RE.findall(init_section)) - {"--help"}) == (main_flags_by_subcommand["init"] - {"--help"})
    assert (set(_FLAG_RE.findall(prebuild_section)) - {"--help"}) == (main_flags_by_subcommand["prebuild"] - {"--help"})
    assert (set(_FLAG_RE.findall(lock_section)) - {"--help"}) == (main_flags_by_subcommand["lock"] - {"--help"})

    inspect_flags: set[str] = set()
    for flags in inspect_flags_by_subcommand.values():
        inspect_flags.update(flags)
    assert (set(_FLAG_RE.findall(inspect_section)) - {"--help"}) == (inspect_flags - {"--help"})
