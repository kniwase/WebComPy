# browser-dualrun: skip
from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DISTRIBUTIONS: dict[str, str] = {
    "webcompy": "webcompy",
    "webcompy-server": "webcompy_server",
    "webcompy-cli": "webcompy_cli",
    "webcompy-testing": "webcompy_testing",
    "webcompy-data": "webcompy_data",
    "webcompy-data-server": "webcompy_data_server",
}
DISTRIBUTION_NAMES = frozenset(DISTRIBUTIONS)
VERSION_MODULE = REPO_ROOT / "packages" / "webcompy" / "src" / "webcompy" / "_version.py"
_DEP_NAME_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)")
_MODULE_VERSION_RE = re.compile(r'(?m)^__version__ = "([^"]*)"$')


def _load_pyproject(dist_name: str) -> dict[str, object]:
    path = REPO_ROOT / "packages" / dist_name / "pyproject.toml"
    return tomllib.loads(path.read_text(encoding="utf-8"))


def _read_module_version() -> str:
    matches = _MODULE_VERSION_RE.findall(VERSION_MODULE.read_text(encoding="utf-8"))
    assert len(matches) == 1
    return matches[0]


def _normalize_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


pytestmark = pytest.mark.spec("INV-RELEASE-002")


class TestPackageDistributionMetadata:
    def test_lockstep_versions_agree(self) -> None:
        expected = _read_module_version()
        for dist_name in DISTRIBUTIONS:
            project = _load_pyproject(dist_name)["project"]
            assert isinstance(project, dict)
            assert project["version"] == expected

    def test_internal_dependencies_are_pinned_in_lockstep(self) -> None:
        expected = _read_module_version()
        for dist_name in DISTRIBUTIONS:
            project = _load_pyproject(dist_name)["project"]
            assert isinstance(project, dict)

            requirements: list[str] = []
            deps = project.get("dependencies", [])
            assert isinstance(deps, list)
            requirements.extend(str(item) for item in deps)

            opt_deps = project.get("optional-dependencies", {})
            assert isinstance(opt_deps, dict)
            for group_reqs in opt_deps.values():
                assert isinstance(group_reqs, list)
                requirements.extend(str(item) for item in group_reqs)

            for req in requirements:
                head = req.split(";", 1)[0].strip()
                match = _DEP_NAME_RE.match(head)
                assert match is not None
                dep_name = _normalize_name(match.group(1))
                if dep_name in DISTRIBUTION_NAMES:
                    assert head == f"{dep_name}=={expected}", (
                        f"{dist_name}: internal dependency {req!r} must be pinned to '{dep_name}=={expected}'"
                    )

    def test_readme_license_and_pep639_metadata(self) -> None:
        root_license = (REPO_ROOT / "LICENSE.txt").read_bytes()
        for dist_name in DISTRIBUTIONS:
            pkg_dir = REPO_ROOT / "packages" / dist_name
            data = _load_pyproject(dist_name)
            project = data["project"]
            assert isinstance(project, dict)

            assert project.get("readme") == "README.md"
            assert project.get("license") == "MIT"
            assert project.get("license-files") == ["LICENSE"]

            classifiers = project.get("classifiers", [])
            assert isinstance(classifiers, list)
            assert not any(str(c).startswith("License ::") for c in classifiers)

            readme_path = pkg_dir / "README.md"
            assert readme_path.is_file()
            readme_text = readme_path.read_text(encoding="utf-8")
            assert readme_text.strip()
            assert "https://webcompy.net/documents/" in readme_text
            assert "https://webcompy.net/llms.txt" in readme_text
            assert "https://webcompy.net/llms-small.txt" in readme_text
            assert "https://webcompy.net/llms-full.txt" in readme_text

            license_path = pkg_dir / "LICENSE"
            assert license_path.is_file()
            assert license_path.read_bytes() == root_license

    def test_all_packages_include_py_typed_marker(self) -> None:
        for dist_name, import_name in DISTRIBUTIONS.items():
            marker = REPO_ROOT / "packages" / dist_name / "src" / import_name / "py.typed"
            assert marker.is_file(), f"Missing PEP 561 py.typed marker: {marker}"

    def test_core_pyproject_has_no_stale_monorepo_excludes(self) -> None:
        data = _load_pyproject("webcompy")
        tool = data.get("tool", {})
        assert isinstance(tool, dict)
        hatch = tool.get("hatch", {})
        assert isinstance(hatch, dict)
        build = hatch.get("build", {})
        assert isinstance(build, dict)
        excludes = build.get("exclude", [])
        assert "docs_app" not in excludes
        assert "docs" not in excludes
