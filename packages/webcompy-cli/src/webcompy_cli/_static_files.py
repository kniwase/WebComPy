"""Static file discovery for the development server."""

import os
import pathlib
from functools import partial
from re import compile as re_compile
from re import escape as re_escape

from collections.abc import Sequence

from webcompy_cli._exception import WebComPyCliException
from webcompy_cli._secret_guard import assert_no_forbidden_secrets, scan_paths_for_secrets


def _list_up_files(target: pathlib.Path) -> list[pathlib.Path]:
    if target.is_dir():
        return [f for d in sorted(target.iterdir(), key=lambda p: p.name) for f in _list_up_files(d)]
    return [target]


def get_static_files(
    static_file_dir: pathlib.Path,
    *,
    allow_secret_like_files: Sequence[str] = (),
):
    static_file_dir = static_file_dir.absolute()
    if not static_file_dir.exists():
        raise WebComPyCliException(f"Static File dir '{static_file_dir}' does not exist")
    elif not static_file_dir.is_dir():
        raise WebComPyCliException(
            f"'{static_file_dir}' is not directory",
        )
    get_relative_path = partial(re_compile("^" + re_escape(str(static_file_dir) + os.sep)).sub, "")
    rel_paths = tuple(sorted(get_relative_path(str(p)).replace("\\", "/") for p in _list_up_files(static_file_dir)))
    assert_no_forbidden_secrets(
        scan_paths_for_secrets(rel_paths, label="static_files_dir", allow_patterns=allow_secret_like_files)
    )
    return rel_paths
