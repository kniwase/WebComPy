"""Project scaffolding from the bundled template."""

import os
import pathlib
import shutil
import sys
from typing import Any

from webcompy_cli._init_prompt import PromptBackend
from webcompy_cli._init_scaffold import InitOptions


def _get_files(path: pathlib.Path, suffix: str) -> list[str]:
    ret: list[str] = []
    if path.is_dir():
        for p in path.iterdir():
            ret.extend(_get_files(p, suffix))
    elif path.suffix == suffix:
        ret.append(str(path))
    return ret


def init_project(
    options: InitOptions | None = None,
    *,
    force: bool = False,
    explicit_pyproject: bool = False,
    backend: PromptBackend | None = None,
) -> Any:
    import webcompy_cli

    if options is not None or force or explicit_pyproject or backend is not None:
        raise NotImplementedError("Parameterized init_project is not implemented yet")

    template_data_dir = pathlib.Path(webcompy_cli.__file__).parent / "template_data"
    cwd = pathlib.Path().cwd().absolute()
    filepath_pairs = [
        (
            filepath,
            cwd / str(filepath).replace(str(template_data_dir), "").lstrip(os.sep),
        )
        for filepath in map(pathlib.Path, _get_files(template_data_dir, ".py"))
    ]

    files_exist = [p for _, p in filepath_pairs if p.exists()]
    if files_exist:
        for p in files_exist:
            print(p)
        while True:
            ans = input("Some files already exist. Will you overwrite them? (y/N): ")
            if len(ans) == 0 or (ans.isalpha() and ans.lower() in {"y", "n"}):
                if len(ans) == 0 or ans.lower() == "n":
                    sys.exit()
                else:
                    break
            else:
                continue
    for template_filepath, project_filepath in filepath_pairs:
        if not project_filepath.parent.exists():
            os.makedirs(project_filepath.parent)
        if project_filepath.exists():
            os.remove(project_filepath)
        shutil.copy(template_filepath, project_filepath)
        print(project_filepath)
    if not (static_files_dir := (cwd / "app" / "static")).exists():
        os.makedirs(static_files_dir)
    (cwd / "__init__.py").touch()


def run_init_cli(args: dict[str, Any], *, backend: PromptBackend | None = None) -> None:
    """Temporary CLI entry point delegating to :func:`init_project`."""
    del args, backend
    raise NotImplementedError("run_init_cli is not implemented yet")
