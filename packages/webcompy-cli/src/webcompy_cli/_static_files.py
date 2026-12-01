"""Static file discovery for the development server."""

import os
import pathlib
from functools import partial
from re import compile as re_compile
from re import escape as re_escape

from webcompy_cli._exception import WebComPyCliException


def _list_up_files(target: pathlib.Path) -> list[pathlib.Path]:
    if target.is_dir():
        return [f for d in sorted(target.iterdir(), key=lambda p: p.name) for f in _list_up_files(d)]
    return [target]


def get_static_files(static_file_dir: pathlib.Path):
    static_file_dir = static_file_dir.absolute()
    if not static_file_dir.exists():
        raise WebComPyCliException(f"Static File dir '{static_file_dir}' does not exist")
    elif not static_file_dir.is_dir():
        raise WebComPyCliException(
            f"'{static_file_dir}' is not directory",
        )
    get_relative_path = partial(re_compile("^" + re_escape(str(static_file_dir) + os.sep)).sub, "")
    return tuple(sorted(get_relative_path(str(p)).replace("\\", "/") for p in _list_up_files(static_file_dir)))
