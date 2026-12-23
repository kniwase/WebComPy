# browser-dualrun: skip
from __future__ import annotations

import importlib.util
import io
import re
import sys
import tarfile
import zipfile
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"


def _load_script(name: str) -> ModuleType:
    module_name = f"_release_script_{name}"
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS_DIR / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _make_tree(root: Path, version: str = "0.0.13", *, extra_tool_version: bool = False) -> Path:
    module = _load_script("bump_version")
    tool_block = '\n[tool.custom]\nversion = "99"\n' if extra_tool_version else ""
    pyprojects = {
        "webcompy": (
            f'[project]\nname = "webcompy"\nversion = "{version}"\n\n'
            f'[project.optional-dependencies]\nserver = ["webcompy-server=={version}"]\n'
            f'cli = ["webcompy-cli=={version}"]\n'
            f'data = ["webcompy-data=={version}"]\n'
            f'data-server = ["webcompy-data-server=={version}"]\n'
            f'full = [\n    "webcompy-server=={version}",\n    "webcompy-cli=={version}",\n    "webcompy-testing=={version}",\n    "webcompy-data=={version}",\n    "webcompy-data-server=={version}",\n]\n'
            f"{tool_block}"
        ),
        "webcompy-server": (
            f'[project]\nname = "webcompy-server"\nversion = "{version}"\n'
            f'dependencies = [\n    "webcompy=={version}",\n    "starlette",\n]\n'
            f"{tool_block}"
        ),
        "webcompy-cli": (
            f'[project]\nname = "webcompy-cli"\nversion = "{version}"\n'
            f'dependencies = [\n    "webcompy=={version}",\n    "webcompy-server=={version}",\n]\n'
            f"{tool_block}"
        ),
        "webcompy-testing": (
            f'[project]\nname = "webcompy-testing"\nversion = "{version}"\n'
            f'dependencies = [\n    "webcompy=={version}",\n    "webcompy-server=={version}",\n]\n'
            f"{tool_block}"
        ),
        "webcompy-data": (
            f'[project]\nname = "webcompy-data"\nversion = "{version}"\n'
            f'dependencies = [\n    "webcompy=={version}",\n]\n'
            f"{tool_block}"
        ),
        "webcompy-data-server": (
            f'[project]\nname = "webcompy-data-server"\nversion = "{version}"\n'
            f'dependencies = [\n    "webcompy=={version}",\n    "webcompy-server=={version}",\n    "webcompy-data=={version}",\n]\n'
            f"{tool_block}"
        ),
    }
    for name in module.PACKAGE_DISTRIBUTIONS:
        pkg = root / "packages" / name
        pkg.mkdir(parents=True)
        (pkg / "pyproject.toml").write_text(pyprojects[name], encoding="utf-8")
    src = root / "packages" / "webcompy" / "src" / "webcompy"
    src.mkdir(parents=True)
    (src / "_version.py").write_text(f'"""Version."""\n\n__version__ = "{version}"\n', encoding="utf-8")
    return root


def _point_at(module: ModuleType, root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "ROOT", root)
    monkeypatch.setattr(
        module,
        "PYPROJECT_FILES",
        [root / "packages" / name / "pyproject.toml" for name in module.PACKAGE_DISTRIBUTIONS],
    )
    monkeypatch.setattr(module, "VERSION_MODULE", root / "packages" / "webcompy" / "src" / "webcompy" / "_version.py")


@pytest.fixture
def bump_version() -> ModuleType:
    return _load_script("bump_version")


@pytest.fixture
def changelog_section() -> ModuleType:
    return _load_script("changelog_section")


@pytest.fixture
def verify_dists() -> ModuleType:
    return _load_script("verify_built_distributions")


pytestmark = pytest.mark.spec("INV-RELEASE-003")


class TestPep440ParsingAndOrdering:
    def test_accepts_finals_and_prereleases(self, bump_version: ModuleType) -> None:
        for text in ("0.0.13", "0.0.14", "0.0.14a1", "0.0.14b2", "0.0.14rc1", "1.22.3rc10"):
            assert bump_version.parse_version(text) is not None

    def test_rejects_invalid_and_unallowed_dev_versions(self, bump_version: ModuleType) -> None:
        for text in ("1.2", "01.2.3", "0.1.0rc0", "0.1.0-rc1", "v1.2.3", "1.2.3 ", "", "0.1.0.dev1"):
            assert bump_version.parse_version(text) is None
        assert bump_version.parse_version("0.1.0.dev1", allow_dev=True) is not None
        assert bump_version.parse_version("0.1.0rc1.dev42", allow_dev=True) is not None

    def test_pep440_ordering(self, bump_version: ModuleType) -> None:
        ordered = [
            "0.0.13",
            "0.0.14.dev1",
            "0.0.14a1.dev1",
            "0.0.14a1",
            "0.0.14a2",
            "0.0.14b1",
            "0.0.14rc1.dev3",
            "0.0.14rc1",
            "0.0.14rc2",
            "0.0.14",
            "0.0.15a1",
            "0.1.0",
        ]
        keys = [bump_version.parse_version(v, allow_dev=True).sort_key for v in ordered]
        assert keys == sorted(keys)
        assert len(set(keys)) == len(keys)


class TestComputeNext:
    def test_final_increments(self, bump_version: ModuleType) -> None:
        assert bump_version.compute_next("0.0.13", "patch") == "0.0.14"
        assert bump_version.compute_next("0.0.13", "minor") == "0.1.0"
        assert bump_version.compute_next("0.0.13", "major") == "1.0.0"
        assert bump_version.compute_next("0.0.13", "rc") == "0.0.14rc1"
        assert bump_version.compute_next("0.0.13", "a") == "0.0.14a1"

    def test_prerelease_increments_and_refusals(self, bump_version: ModuleType) -> None:
        assert bump_version.compute_next("0.0.14a1", "a") == "0.0.14a2"
        assert bump_version.compute_next("0.0.14a2", "b") == "0.0.14b1"
        assert bump_version.compute_next("0.0.14b1", "rc") == "0.0.14rc1"
        assert bump_version.compute_next("0.0.14rc1", "rc") == "0.0.14rc2"
        with pytest.raises(SystemExit) as exc_back:
            bump_version.compute_next("0.0.14rc1", "a")
        assert exc_back.value.code == 1
        with pytest.raises(SystemExit) as exc_ambiguous:
            bump_version.compute_next("0.0.14rc1", "patch")
        assert exc_ambiguous.value.code == 1


class TestConsistencyAndScopedWrite:
    def test_clean_tree_and_pins_agree(
        self, bump_version: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _make_tree(tmp_path)
        _point_at(bump_version, tmp_path, monkeypatch)
        versions = bump_version.read_tree_versions()
        problems, current = bump_version.consistency_problems(versions)
        assert problems == []
        assert current == "0.0.13"

    def test_detects_internal_dependency_pin_drift(
        self, bump_version: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _make_tree(tmp_path, version="0.0.14")
        _point_at(bump_version, tmp_path, monkeypatch)
        cli_toml = tmp_path / "packages" / "webcompy-cli" / "pyproject.toml"
        cli_toml.write_text(
            cli_toml.read_text(encoding="utf-8").replace("webcompy==0.0.14", "webcompy==0.0.13"), encoding="utf-8"
        )
        problems, current = bump_version.consistency_problems(bump_version.read_tree_versions())
        assert current == "0.0.14"
        assert any("webcompy==0.0.14" in p and "webcompy==0.0.13" in p for p in problems)

    def test_detects_optional_dependency_pin_drift(
        self, bump_version: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _make_tree(tmp_path, version="0.0.14")
        _point_at(bump_version, tmp_path, monkeypatch)
        core_toml = tmp_path / "packages" / "webcompy" / "pyproject.toml"
        core_toml.write_text(
            core_toml.read_text(encoding="utf-8").replace("webcompy-cli==0.0.14", "webcompy-cli"), encoding="utf-8"
        )
        problems, _ = bump_version.consistency_problems(bump_version.read_tree_versions())
        assert any("optional-dependencies" in p for p in problems)

    def test_write_updates_versions_and_pins_without_touching_tool_table(
        self, bump_version: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _make_tree(tmp_path, version="0.0.13", extra_tool_version=True)
        _point_at(bump_version, tmp_path, monkeypatch)
        written = bump_version.write_versions("0.0.14rc1")
        assert len(written) == 7
        problems, current = bump_version.consistency_problems(bump_version.read_tree_versions())
        assert problems == []
        assert current == "0.0.14rc1"
        core_text = (tmp_path / "packages" / "webcompy" / "pyproject.toml").read_text(encoding="utf-8")
        assert '[tool.custom]\nversion = "99"' in core_text
        assert '"webcompy-server==0.0.14rc1"' in core_text
        assert '"webcompy-cli==0.0.14rc1"' in core_text

    def test_environment_marker_internal_pins_are_checked_and_preserved(
        self, bump_version: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _make_tree(tmp_path, version="0.0.13")
        _point_at(bump_version, tmp_path, monkeypatch)
        server_toml = tmp_path / "packages" / "webcompy-server" / "pyproject.toml"
        server_toml.write_text(
            server_toml.read_text(encoding="utf-8").replace(
                '"webcompy==0.0.13"', "\"webcompy==0.0.13; python_version >= '3.12'\""
            ),
            encoding="utf-8",
        )
        problems, current = bump_version.consistency_problems(bump_version.read_tree_versions())
        assert problems == []
        assert current == "0.0.13"

        bump_version.write_versions("0.0.14")
        updated = server_toml.read_text(encoding="utf-8")
        assert "\"webcompy==0.0.14; python_version >= '3.12'\"" in updated
        problems_after, current_after = bump_version.consistency_problems(bump_version.read_tree_versions())
        assert problems_after == []
        assert current_after == "0.0.14"


class TestCheckAndCliModes:
    def test_base_comparison_supports_prerelease_to_final(
        self, bump_version: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _make_tree(tmp_path, version="0.0.14")
        _point_at(bump_version, tmp_path, monkeypatch)
        monkeypatch.setattr(bump_version, "read_base_version", lambda ref: "0.0.14rc1")
        assert bump_version.run_check("origin/main") == 0
        monkeypatch.setattr(bump_version, "read_base_version", lambda ref: "0.0.14")
        assert bump_version.run_check("origin/main") == 1

    def test_ephemeral_dev_stamps_all_locations_and_pins(
        self,
        bump_version: ModuleType,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        _make_tree(tmp_path, version="0.0.13")
        _point_at(bump_version, tmp_path, monkeypatch)
        assert bump_version.main(["--ephemeral-dev", "42"]) == 0
        assert capsys.readouterr().out.strip() == "0.0.13.dev42"
        problems, current = bump_version.consistency_problems(bump_version.read_tree_versions(), allow_dev=True)
        assert problems == []
        assert current == "0.0.13.dev42"

    def test_is_prerelease_and_is_greater_cli(self, bump_version: ModuleType) -> None:
        assert bump_version.main(["--is-prerelease", "0.0.14rc1"]) == 0
        assert bump_version.main(["--is-prerelease", "0.0.14"]) == 1
        assert bump_version.main(["--is-greater", "0.0.14", "0.0.14rc1"]) == 0
        assert bump_version.main(["--is-greater", "0.0.14rc1", "0.0.14"]) == 1
        assert bump_version.main(["--is-greater", "0.0.14", "0.0.14"]) == 1

    def test_cli_misuse_is_rejected(self, bump_version: ModuleType) -> None:
        with pytest.raises(SystemExit) as exc1:
            bump_version.main(["--since-tag", "v0.0.13"])
        assert exc1.value.code == 2
        with pytest.raises(SystemExit) as exc2:
            bump_version.main(["--base-ref", "origin/main"])
        assert exc2.value.code == 2

    def test_list_changes_matches_conventional_types_case_insensitively(
        self, bump_version: ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        from subprocess import CompletedProcess

        monkeypatch.setattr(bump_version, "_detect_latest_tag", lambda: "v0.0.13")
        monkeypatch.setattr(
            bump_version.subprocess,
            "run",
            lambda *args, **kwargs: CompletedProcess(
                args=args[0], returncode=0, stdout="Feat: add widget\nFIX(core): resolve crash\n", stderr=""
            ),
        )
        assert bump_version.run_list_changes(None) == 0
        out = capsys.readouterr().out
        assert "### Added\n\n- Feat: add widget" in out
        assert "### Fixed\n\n- FIX(core): resolve crash" in out


class TestChangelogSection:
    SAMPLE = (
        "# Changelog\n\n## [Unreleased]\n\n"
        "## [0.0.14] - 2026-12-03\n\n"
        "### Added\n\n"
        "- Automated release workflow\n\n"
        "```markdown\n## [0.0.14] - inside fence should not split\n```\n\n"
        "## [0.0.14rc1] - 2026-12-02\n\n"
        "- Release candidate verification\n"
    )

    def test_extracts_strict_section_and_ignores_fenced_headings(self, changelog_section: ModuleType) -> None:
        body, err = changelog_section.find_section(self.SAMPLE, "0.0.14", strict=True)
        assert err is None
        assert body is not None
        assert "- Automated release workflow" in body
        assert "## [0.0.14] - inside fence should not split" in body
        assert "Release candidate verification" not in body

    def test_rejects_duplicate_sections(self, changelog_section: ModuleType) -> None:
        dup = "## [0.0.14] - 2026-12-03\n\n- first\n\n## [0.0.14] - 2026-12-04\n\n- second\n"
        body, err = changelog_section.find_section(dup, "0.0.14", strict=True)
        assert body is None
        assert err is not None and "duplicate" in err

    def test_rejects_subheading_only_and_comment_only_sections(self, changelog_section: ModuleType) -> None:
        subheading_only = "## [0.0.14] - 2026-12-03\n\n### Added\n\n### Fixed\n"
        body, err = changelog_section.find_section(subheading_only, "0.0.14", strict=True)
        assert body is None and err is not None

        comment_only = "## [0.0.14] - 2026-12-03\n\n<!-- placeholder -->\n"
        body2, err2 = changelog_section.find_section(comment_only, "0.0.14", strict=True)
        assert body2 is None and err2 is not None

    def test_strict_validates_calendar_date(self, changelog_section: ModuleType) -> None:
        bad_date = "## [0.0.14] - 2026-02-30\n\n- invalid calendar date\n"
        body, err = changelog_section.find_section(bad_date, "0.0.14", strict=True)
        assert body is None and err is not None

        no_date = "## [0.0.14]\n\n- missing date\n"
        body2, err2 = changelog_section.find_section(no_date, "0.0.14", strict=True)
        assert body2 is None and err2 is not None
        body3, err3 = changelog_section.find_section(no_date, "0.0.14", strict=False)
        assert body3 == "- missing date\n" and err3 is None

    def test_repo_changelog_sections_validate_strict(self, changelog_section: ModuleType) -> None:
        text = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        versions = [
            match.group(1)
            for line in text.splitlines()
            if (match := re.match(r"## \[([^\]]+)\]", line)) is not None and match.group(1) != "Unreleased"
        ]
        for version in versions:
            body, err = changelog_section.find_section(text, version, strict=True)
            assert err is None, f"CHANGELOG.md section [{version}] failed strict validation: {err}"
            assert body is not None

        unlisted_body, unlisted_err = changelog_section.find_section(text, "999.999.999", strict=True)
        assert unlisted_body is None and unlisted_err is not None


def _build_synthetic_dists(
    root: Path,
    version: str,
    *,
    break_pin: bool = False,
    break_sdist_pin: bool = False,
    drop_py_typed: bool = False,
    break_runtime_hash: bool = False,
    add_runtime_map: bool = False,
) -> None:
    import hashlib
    import json

    pkgs = {
        "webcompy": ("webcompy", [f"webcompy-cli=={version}; extra == 'cli'"]),
        "webcompy-server": ("webcompy_server", [f"webcompy=={version}", "starlette"]),
        "webcompy-cli": (
            "webcompy_cli",
            [f"webcompy=={'0.0.1' if break_pin else version}", f"webcompy-server=={version}"],
        ),
        "webcompy-testing": ("webcompy_testing", [f"webcompy=={version}", f"webcompy-server=={version}"]),
        "webcompy-data": ("webcompy_data", [f"webcompy=={version}"]),
        "webcompy-data-server": (
            "webcompy_data_server",
            [f"webcompy=={version}", f"webcompy-server=={version}", f"webcompy-data=={version}"],
        ),
    }
    for dist_name, (import_name, requires) in pkgs.items():
        pkg_dir = root / dist_name
        pkg_dir.mkdir(parents=True, exist_ok=True)
        dist_norm = dist_name.replace("-", "_")
        meta_lines = [
            "Metadata-Version: 2.4",
            f"Name: {dist_name}",
            f"Version: {version}",
            "License-Expression: MIT",
            *[f"Requires-Dist: {req}" for req in requires],
            "",
            f"# {dist_name}",
            "",
        ]
        meta_bytes = "\n".join(meta_lines).encode("utf-8")
        sdist_requires = (
            ["webcompy==0.0.1", f"webcompy-server=={version}"]
            if (break_sdist_pin and dist_name == "webcompy-cli")
            else requires
        )
        sdist_meta_bytes = "\n".join(
            [
                "Metadata-Version: 2.4",
                f"Name: {dist_name}",
                f"Version: {version}",
                "License-Expression: MIT",
                *[f"Requires-Dist: {req}" for req in sdist_requires],
                "",
                f"# {dist_name}",
                "",
            ]
        ).encode("utf-8")

        whl_path = pkg_dir / f"{dist_norm}-{version}-py3-none-any.whl"
        with zipfile.ZipFile(whl_path, "w") as zf:
            zf.writestr(f"{import_name}/__init__.py", "")
            if not (drop_py_typed and dist_name == "webcompy-server"):
                zf.writestr(f"{import_name}/py.typed", "")
            zf.writestr(f"{dist_norm}-{version}.dist-info/METADATA", meta_bytes)
            zf.writestr(f"{dist_norm}-{version}.dist-info/licenses/LICENSE", "MIT License\n")
            if dist_name == "webcompy":
                zf.writestr("webcompy/template/__init__.py", "")
                zf.writestr("webcompy/ui/_styles/tokens.css", ":root {}")
                zf.writestr("webcompy/ports/_browser/_raw.pyi", "")
                zf.writestr("webcompy/plugin/__init__.pyi", "")
            if dist_name == "webcompy-server":
                bundles = {
                    "main.js": b"export const main = 1;\n",
                    "pre-paint.js": b"(function(){})();\n",
                    "worker-entry.js": b"export const worker = 1;\n",
                }
                manifest: dict[str, str] = {}
                for logical, content in bundles.items():
                    zf.writestr(f"webcompy_server/_runtime/{logical}", content)
                    digest = hashlib.sha256(content).hexdigest()[:8]
                    if break_runtime_hash and logical == "main.js":
                        digest = "00000000"
                    stem = logical.removesuffix(".js")
                    manifest[logical] = f"{stem}.{digest}.js"
                zf.writestr("webcompy_server/_runtime/manifest.json", json.dumps(manifest, indent=2) + "\n")
                if add_runtime_map:
                    zf.writestr("webcompy_server/_runtime/main.js.map", "{}")

        sdist_path = pkg_dir / f"{dist_norm}-{version}.tar.gz"
        prefix = f"{dist_norm}-{version}"
        with tarfile.open(sdist_path, "w:gz") as tf:
            for rel, content in (
                ("README.md", f"# {dist_name}\n".encode()),
                ("LICENSE", b"MIT License\n"),
                (f"src/{import_name}/py.typed", b""),
                ("PKG-INFO", sdist_meta_bytes),
            ):
                info = tarfile.TarInfo(name=f"{prefix}/{rel}")
                info.size = len(content)
                tf.addfile(info, io.BytesIO(content))


class TestVerifyBuiltDistributions:
    def test_valid_synthetic_archives_pass(self, verify_dists: ModuleType, tmp_path: Path) -> None:
        _build_synthetic_dists(tmp_path, "0.0.14")
        wheels, errors = verify_dists.verify_archives(tmp_path, "0.0.14")
        assert errors == []
        assert len(wheels) == 6
        assert verify_dists.main(["--version", "0.0.14", "--dist-dir", str(tmp_path), "--skip-install"]) == 0

    def test_detects_mismatched_internal_pin_and_missing_py_typed(
        self, verify_dists: ModuleType, tmp_path: Path
    ) -> None:
        _build_synthetic_dists(tmp_path, "0.0.14", break_pin=True, drop_py_typed=True)
        _, errors = verify_dists.verify_archives(tmp_path, "0.0.14")
        assert any("Requires-Dist" in err for err in errors)
        assert any("py.typed" in err for err in errors)

    def test_detects_mismatched_internal_pin_in_sdist_pkg_info(self, verify_dists: ModuleType, tmp_path: Path) -> None:
        _build_synthetic_dists(tmp_path, "0.0.14", break_sdist_pin=True)
        _, errors = verify_dists.verify_archives(tmp_path, "0.0.14")
        assert any("webcompy_cli-0.0.14.tar.gz" in err and "Requires-Dist" in err for err in errors)

    def test_detects_runtime_bundle_hash_mismatch(self, verify_dists: ModuleType, tmp_path: Path) -> None:
        _build_synthetic_dists(tmp_path, "0.0.14", break_runtime_hash=True)
        _, errors = verify_dists.verify_archives(tmp_path, "0.0.14")
        assert any("main.js" in err and ("stale" in err or "hash" in err) for err in errors)

    def test_detects_runtime_source_map_in_wheel(self, verify_dists: ModuleType, tmp_path: Path) -> None:
        _build_synthetic_dists(tmp_path, "0.0.14", add_runtime_map=True)
        _, errors = verify_dists.verify_archives(tmp_path, "0.0.14")
        assert any(".js.map" in err for err in errors)
