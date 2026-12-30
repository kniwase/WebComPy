"""Deterministic wheel building for ``webcompy`` and application packages."""

from __future__ import annotations

import base64
import hashlib
import os
import pathlib
import re
import zipfile
from collections.abc import Iterable, Sequence

_DETERMINISTIC_DATE_TIME = (1980, 1, 1, 0, 0, 0)
_DETERMINISTIC_CREATE_SYSTEM = 3
_DETERMINISTIC_EXTERNAL_ATTR = 0o100644 << 16
_ALWAYS_PRUNED_DIRS: frozenset[str] = frozenset(
    {"__pycache__", ".git", ".venv", "venv", ".webcompy_modules", ".webcompy-build"}
)


def _is_excluded_dir(
    dir_path: pathlib.Path,
    package_dir: pathlib.Path,
    extra_rel_prefixes: frozenset[str] = frozenset(),
) -> bool:
    name = dir_path.name
    if name in _ALWAYS_PRUNED_DIRS:
        return True
    if name.startswith(".staging-") or (name.startswith(".") and ".staging-" in name):
        return True
    if extra_rel_prefixes:
        try:
            rel_posix = dir_path.relative_to(package_dir).as_posix()
        except ValueError:
            return False
        return any(rel_posix == prefix or rel_posix.startswith(prefix + "/") for prefix in extra_rel_prefixes)
    return False


def _is_inside_excluded_dir(
    filepath: pathlib.Path,
    package_dir: pathlib.Path,
    extra_rel_prefixes: frozenset[str] = frozenset(),
) -> bool:
    """Return whether a file resides beneath an excluded directory inside ``package_dir``.

    Walks ancestor directories within ``package_dir`` so glob-discovered
    ``package_data`` files that bypass ``os.walk`` pruning are filtered
    identically to walked package files.

    Args:
        filepath: Candidate file path to evaluate.
        package_dir: Root directory of the package being scanned.
        extra_rel_prefixes: Optional POSIX directory prefixes relative to
            ``package_dir`` that should also be excluded.

    Returns:
        ``True`` if any ancestor directory of ``filepath`` inside
        ``package_dir`` matches ``_is_excluded_dir()``, otherwise ``False``.

    """
    try:
        rel = filepath.relative_to(package_dir)
    except ValueError:
        return False
    current = package_dir
    for part in rel.parts[:-1]:
        current = current / part
        if _is_excluded_dir(current, package_dir, extra_rel_prefixes):
            return True
    return False


def _write_zip_entry(zf: zipfile.ZipFile, arc_path: str, data: bytes | str) -> None:
    info = zipfile.ZipInfo(arc_path, date_time=_DETERMINISTIC_DATE_TIME)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = _DETERMINISTIC_CREATE_SYSTEM
    info.external_attr = _DETERMINISTIC_EXTERNAL_ATTR
    zf.writestr(info, data)


def _discover_packages(
    package_dir: pathlib.Path,
    exclude_rel_prefixes: Iterable[str] | None = None,
) -> list[str]:
    packages: set[str] = set()
    if not package_dir.is_dir():
        return []
    extra = frozenset(p.strip("/") for p in (exclude_rel_prefixes or ()) if p.strip("/"))
    for root, dirs, files in os.walk(package_dir):
        root_path = pathlib.Path(root)
        if root_path != package_dir and _is_excluded_dir(root_path, package_dir, extra):
            dirs[:] = []
            continue
        dirs[:] = sorted(d for d in dirs if not _is_excluded_dir(root_path / d, package_dir, extra))
        sorted_files = sorted(files)
        if "__init__.py" in sorted_files:
            rel = root_path.relative_to(package_dir.parent)
            packages.add(str(rel).replace(os.sep, "."))
        elif root_path == package_dir:
            for filename in sorted_files:
                if filename.endswith(".py") and filename != "__init__.py":
                    packages.add(filename[:-3])
    return sorted(packages)


def _collect_package_files(
    package_dir: pathlib.Path,
    packages: list[str],
    package_data: dict[str, list[str]] | None = None,
    exclude_rel_prefixes: Iterable[str] | None = None,
    allow_secret_like_files: Sequence[str] = (),
) -> list[tuple[pathlib.Path, str]]:
    from webcompy_cli._secret_guard import assert_no_forbidden_archive_paths

    files: list[tuple[pathlib.Path, str]] = []
    parent = package_dir.parent
    seen: set[str] = set()
    extra = frozenset(p.strip("/") for p in (exclude_rel_prefixes or ()) if p.strip("/"))
    for pkg in packages:
        pkg_rel = pkg.replace(".", os.sep)
        pkg_path = parent / pkg_rel
        single_module_py = pkg_path / f"{pkg}.py"
        direct_single_py = package_dir / f"{pkg}.py"
        if pkg_path.is_dir() and not (pkg_path / "__init__.py").exists():
            if single_module_py.is_file():
                arc_path = f"{pkg}.py"
                if arc_path not in seen:
                    seen.add(arc_path)
                    files.append((single_module_py, arc_path))
            continue
        if not pkg_path.is_dir():
            if not (package_dir / "__init__.py").exists() and direct_single_py.is_file():
                arc_path = f"{pkg}.py"
                if arc_path not in seen:
                    seen.add(arc_path)
                    files.append((direct_single_py, arc_path))
            continue
        for root, dirs, filenames in os.walk(pkg_path):
            root_path = pathlib.Path(root)
            if root_path != package_dir and _is_excluded_dir(root_path, package_dir, extra):
                dirs[:] = []
                continue
            dirs[:] = sorted(d for d in dirs if not _is_excluded_dir(root_path / d, package_dir, extra))
            for filename in sorted(filenames):
                filepath = root_path / filename
                arc_path = str(filepath.relative_to(parent)).replace(os.sep, "/")
                if arc_path in seen:
                    continue
                if filename.endswith((".py", ".pyi", ".css")) or filename == "py.typed":
                    seen.add(arc_path)
                    files.append((filepath, arc_path))
        if package_data and pkg in package_data:
            for pattern in package_data[pkg]:
                data_pkg_rel = pkg.replace(".", os.sep)
                for filepath in sorted(pathlib.Path(parent / data_pkg_rel).glob(pattern)):
                    if filepath.is_file() and not _is_inside_excluded_dir(filepath, package_dir, extra):
                        arc_path = str(filepath.relative_to(parent)).replace(os.sep, "/")
                        if arc_path not in seen:
                            seen.add(arc_path)
                            files.append((filepath, arc_path))
    sorted_files = sorted(files, key=lambda item: item[1])
    assert_no_forbidden_archive_paths(
        (arc_path for _, arc_path in sorted_files),
        allow_patterns=allow_secret_like_files,
    )
    return sorted_files


def _sha256_b64(data: bytes) -> str:
    digest = hashlib.sha256(data).digest()
    return "sha256=" + base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def _normalize_name(name: str) -> str:
    return re.sub(r"[-_.]+", "_", name).lower()


def get_wheel_filename(name: str, version: str) -> str:
    """Return the PEP 427 wheel filename for a pure-Python distribution.

    Args:
        name: Distribution name before PEP 427 normalization.
        version: Distribution version string.

    Returns:
        Normalized wheel filename ending in ``-py3-none-any.whl``.

    """
    return f"{_normalize_name(name)}-{version}-py3-none-any.whl"


def get_zip_filename(name: str, version: str) -> str:
    """Return the archive filename for a pure-Python ``files``-mode zip archive.

    Args:
        name: Distribution name before PEP 427 normalization.
        version: Distribution version string.

    Returns:
        Normalized zip filename ending in ``.zip``.

    """
    return f"{_normalize_name(name)}-{version}.zip"


def _write_metadata(name: str, version: str) -> str:
    return f"Metadata-Version: 2.4\nName: {name}\nVersion: {version}\n"


def _write_wheel() -> str:
    return "Wheel-Version: 1.0\nGenerator: webcompy\nRoot-Is-Purelib: true\nTag: py3-none-any\n"


def _write_record(
    entries: list[tuple[str, str, int]],
    dist_info: str,
) -> str:
    lines: list[str] = []
    for arc_path, hash_val, size in entries:
        lines.append(f"{arc_path},{hash_val},{size}")
    record_path = f"{dist_info}/RECORD"
    lines.append(f"{record_path},,")
    return "\n".join(lines) + "\n"


def _compute_canonical_wheel_hash(
    dist_name: str,
    payload_entries: Sequence[tuple[str, bytes]],
    top_levels: Iterable[str],
    wheel_content: bytes,
) -> str:
    """Compute an 8-character content digest from canonical wheel inputs.

    The hash inputs, field order, and uniform length-prefixed framing
    (``tag || NUL || 8-byte big-endian length || data``) are frozen;
    changing them rotates all ``0+sha.<hash8>`` wheel filenames. Inputs
    are normalized by deduplicating and sorting ``top_levels`` and
    lexicographically sorting ``payload_entries`` by archive path.
    ``METADATA`` (which embeds the derived version) and ``RECORD`` are
    intentionally excluded to avoid hash circularity.

    Args:
        dist_name: Normalized PEP 427 distribution name.
        payload_entries: Sequence of ``(arc_path, raw_bytes)`` payload entries.
        top_levels: Discovered top-level package/module names.
        wheel_content: Raw UTF-8 bytes of the ``.dist-info/WHEEL`` file.

    Returns:
        First 8 lowercase hexadecimal characters of the SHA-256 digest.

    """
    sorted_entries = sorted(payload_entries, key=lambda item: item[0])
    top_level_bytes = ("\n".join(sorted(set(top_levels))) + "\n").encode("utf-8")

    digest = hashlib.sha256()

    def _feed(tag: bytes, data: bytes) -> None:
        digest.update(tag)
        digest.update(b"\x00")
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)

    _feed(b"dist_name", dist_name.encode("utf-8"))
    _feed(b"wheel", wheel_content)
    _feed(b"top_level", top_level_bytes)
    _feed(b"entry_count", len(sorted_entries).to_bytes(8, "big"))
    for arc_path, content in sorted_entries:
        _feed(b"arc_path", arc_path.encode("utf-8"))
        _feed(b"content", content)
    return digest.hexdigest()[:8]


def _write_wheel_archive(
    wheel_path: pathlib.Path,
    name: str,
    version: str,
    payload_entries: Sequence[tuple[str, bytes]],
    top_levels: Iterable[str],
) -> pathlib.Path:
    """Write a PEP 427 pure-Python wheel archive in a single deterministic pass.

    Payload entries are sorted lexicographically by archive path and written
    before ``{dist_info}/METADATA``, ``{dist_info}/WHEEL``,
    ``{dist_info}/top_level.txt``, and ``{dist_info}/RECORD``, with normalized
    ``ZipInfo`` metadata (``date_time``, ``create_system``, ``external_attr``).

    Args:
        wheel_path: Destination path for the generated ``.whl`` archive.
        name: Distribution name written into metadata and ``.dist-info`` paths.
        version: Distribution version written into metadata and ``.dist-info``.
        payload_entries: Sequence of ``(arc_path, raw_bytes)`` payload entries.
        top_levels: Discovered top-level package/module names written sorted and
            deduplicated into ``top_level.txt``.

    Returns:
        Path to the written ``.whl`` archive.

    """
    dist_name = _normalize_name(name)
    dist_info = f"{dist_name}-{version}.dist-info"
    sorted_entries = sorted(payload_entries, key=lambda item: item[0])

    if wheel_path.exists():
        os.remove(wheel_path)

    metadata_bytes = _write_metadata(name, version).encode("utf-8")
    wheel_bytes = _write_wheel().encode("utf-8")
    top_level_bytes = ("\n".join(sorted(set(top_levels))) + "\n").encode("utf-8")

    metadata_path = f"{dist_info}/METADATA"
    wheel_meta_path = f"{dist_info}/WHEEL"
    top_level_path = f"{dist_info}/top_level.txt"

    record_entries: list[tuple[str, str, int]] = []
    with zipfile.ZipFile(wheel_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for arc_path, data in sorted_entries:
            _write_zip_entry(zf, arc_path, data)
            record_entries.append((arc_path, _sha256_b64(data), len(data)))

        for arc_path, data in (
            (metadata_path, metadata_bytes),
            (wheel_meta_path, wheel_bytes),
            (top_level_path, top_level_bytes),
        ):
            _write_zip_entry(zf, arc_path, data)
            record_entries.append((arc_path, _sha256_b64(data), len(data)))

        record_content = _write_record(record_entries, dist_info)
        _write_zip_entry(zf, f"{dist_info}/RECORD", record_content)

    return wheel_path


def _compute_canonical_zip_hash(
    dist_name: str,
    payload_entries: Sequence[tuple[str, bytes]],
) -> str:
    """Compute an 8-character content digest from canonical zip payload inputs.

    Normalizes ``payload_entries`` by lexicographic archive path order and uses
    length-prefixed SHA-256 framing independent of caller versions or filesystem
    traversal order.

    Args:
        dist_name: Normalized distribution name.
        payload_entries: Sequence of ``(arc_path, raw_bytes)`` payload entries.

    Returns:
        First 8 lowercase hexadecimal characters of the SHA-256 digest.

    """
    sorted_entries = sorted(payload_entries, key=lambda item: item[0])
    digest = hashlib.sha256()

    def _feed(tag: bytes, data: bytes) -> None:
        digest.update(tag)
        digest.update(b"\x00")
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)

    _feed(b"dist_name", dist_name.encode("utf-8"))
    _feed(b"entry_count", len(sorted_entries).to_bytes(8, "big"))
    for arc_path, content in sorted_entries:
        _feed(b"arc_path", arc_path.encode("utf-8"))
        _feed(b"content", content)
    return digest.hexdigest()[:8]


def _write_zip_archive(
    zip_path: pathlib.Path,
    payload_entries: Sequence[tuple[str, bytes]],
) -> pathlib.Path:
    """Write a deterministic pure-Python ``.zip`` archive without ``.dist-info/``.

    Payload entries are sorted lexicographically by archive path and written
    with normalized ``ZipInfo`` metadata (``date_time``, ``create_system``,
    ``external_attr``) for direct Pyodide archive extraction.

    Args:
        zip_path: Destination path for the generated ``.zip`` archive.
        payload_entries: Sequence of ``(arc_path, raw_bytes)`` payload entries.

    Returns:
        Path to the written ``.zip`` archive.

    """
    sorted_entries = sorted(payload_entries, key=lambda item: item[0])
    if zip_path.exists():
        os.remove(zip_path)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for arc_path, data in sorted_entries:
            _write_zip_entry(zf, arc_path, data)

    return zip_path


def _collect_multi_package_payload(
    package_dirs: Sequence[tuple[str, pathlib.Path]],
    package_data: dict[str, list[str]] | None = None,
    extra_files: Sequence[tuple[str, bytes]] | None = None,
    exclude_target_name: str | None = None,
    exclude_rel_prefixes: Iterable[str] | None = None,
    allow_secret_like_files: Sequence[str] = (),
) -> tuple[list[tuple[str, bytes]], set[str]]:
    """Collect deduplicated payload bytes and top-level names across multiple packages.

    Traverses ``package_dirs`` in caller order followed by ``extra_files`` with
    first-wins deduplication by archive path, scopes ``exclude_rel_prefixes``
    only to the package matching ``exclude_target_name``, and returns payload
    entries sorted lexicographically by POSIX archive path.

    Args:
        package_dirs: Sequence of ``(package_name, package_dir)`` pairs.
        package_data: Optional mapping of dotted package names to data file glob
            patterns.
        extra_files: Optional ``(archive_path, raw_bytes)`` entries to include.
        exclude_target_name: Package name to which ``exclude_rel_prefixes`` is
            scoped; when ``None``, no prefix exclusion is applied.
        exclude_rel_prefixes: Optional package-relative directory prefixes to
            exclude when traversing ``exclude_target_name``.
        allow_secret_like_files: Optional pinpoint opt-out patterns permitting
            non-secret files matching default secret patterns.

    Returns:
        Tuple of ``(payload_entries, top_levels)`` where ``payload_entries`` is
        a sorted list of ``(arc_path, raw_bytes)`` pairs and ``top_levels`` is
        the set of discovered top-level package names.

    """
    from webcompy_cli._secret_guard import assert_no_forbidden_archive_paths

    top_levels: set[str] = set()
    payload_entries: list[tuple[str, bytes]] = []
    seen: set[str] = set()
    for pkg_name, pkg_dir in package_dirs:
        if pkg_dir.is_file():
            if pkg_dir.suffix in (".py", ".pyi"):
                arc_path = pkg_dir.name
                if arc_path not in seen:
                    seen.add(arc_path)
                    payload_entries.append((arc_path, pkg_dir.read_bytes()))
                top_levels.add(pkg_dir.stem)
            continue
        if pkg_name != exclude_target_name and pkg_dir.is_dir() and not (pkg_dir / "__init__.py").exists():
            norm_mod = pkg_name.replace("-", "_").replace(".", "_")
            single_target: pathlib.Path | None = None
            for cand_name in dict.fromkeys((pkg_name, norm_mod)):
                cand = pkg_dir / f"{cand_name}.py"
                if cand.is_file():
                    single_target = cand
                    break
            if single_target is not None:
                arc_path = single_target.name
                if arc_path not in seen:
                    seen.add(arc_path)
                    payload_entries.append((arc_path, single_target.read_bytes()))
                top_levels.add(single_target.stem)
                continue
        rel_excludes = (
            exclude_rel_prefixes if exclude_target_name is not None and pkg_name == exclude_target_name else None
        )
        packages = _discover_packages(pkg_dir, exclude_rel_prefixes=rel_excludes)
        files = _collect_package_files(
            pkg_dir,
            packages,
            package_data,
            exclude_rel_prefixes=rel_excludes,
            allow_secret_like_files=allow_secret_like_files,
        )
        for filepath, arc_path in files:
            if arc_path not in seen:
                seen.add(arc_path)
                payload_entries.append((arc_path, filepath.read_bytes()))
        for pkg in packages:
            top_levels.add(pkg.split(".")[0])

    if extra_files:
        for arc_path, content in extra_files:
            if arc_path not in seen:
                seen.add(arc_path)
                payload_entries.append((arc_path, content))

    payload_entries.sort(key=lambda item: item[0])
    assert_no_forbidden_archive_paths(
        (arc_path for arc_path, _ in payload_entries),
        allow_patterns=allow_secret_like_files,
    )
    return payload_entries, top_levels


def make_browser_webcompy_wheel(
    webcompy_package_dir: pathlib.Path,
    dest: pathlib.Path,
    version: str,
) -> pathlib.Path:
    """Build a content-hashed browser wheel for the core ``webcompy`` package.

    Args:
        webcompy_package_dir: Root directory of the ``webcompy`` package.
        dest: Output directory where the wheel archive will be written.
        version: Caller version parameter kept for signature compatibility;
            unused because the emitted version is derived canonically from
            wheel contents.

    Returns:
        Path to the created ``webcompy-0+sha.<hash8>-py3-none-any.whl`` file.

    """
    _ = version
    packages = _discover_packages(webcompy_package_dir)
    files = _collect_package_files(webcompy_package_dir, packages)
    payload_entries = sorted(
        ((arc_path, filepath.read_bytes()) for filepath, arc_path in files), key=lambda item: item[0]
    )
    top_levels = {pkg.split(".")[0] for pkg in packages}
    digest = _compute_canonical_wheel_hash(
        _normalize_name("webcompy"),
        payload_entries,
        top_levels,
        _write_wheel().encode("utf-8"),
    )
    hash_version = f"0+sha.{digest}"
    wheel_path = dest / get_wheel_filename("webcompy", hash_version)
    return _write_wheel_archive(wheel_path, "webcompy", hash_version, payload_entries, top_levels)


def make_wheel(
    name: str,
    package_dir: pathlib.Path,
    dest: pathlib.Path,
    version: str,
    package_data: dict[str, list[str]] | None = None,
    allow_secret_like_files: Sequence[str] = (),
) -> pathlib.Path:
    """Build a PEP 427 wheel for a single package with an explicit version.

    Args:
        name: Distribution name for the generated wheel.
        package_dir: Root directory of the Python package.
        dest: Output directory where the wheel archive will be written.
        version: Distribution version string embedded in metadata and filename.
        package_data: Optional mapping of dotted package names to glob patterns
            of additional data files to include.
        allow_secret_like_files: Optional pinpoint opt-out patterns permitting
            non-secret files matching default secret patterns.

    Returns:
        Path to the created ``.whl`` file.

    """
    packages = _discover_packages(package_dir)
    files = _collect_package_files(
        package_dir,
        packages,
        package_data,
        allow_secret_like_files=allow_secret_like_files,
    )
    payload_entries = [(arc_path, filepath.read_bytes()) for filepath, arc_path in files]
    top_levels = {pkg.split(".")[0] for pkg in packages}
    wheel_path = dest / get_wheel_filename(name, version)
    return _write_wheel_archive(wheel_path, name, version, payload_entries, top_levels)


def make_bundled_wheel(
    name: str,
    package_dirs: list[tuple[str, pathlib.Path]],
    dest: pathlib.Path,
    version: str,
    package_data: dict[str, list[str]] | None = None,
    extra_files: list[tuple[str, bytes]] | None = None,
    allow_secret_like_files: Sequence[str] = (),
) -> pathlib.Path:
    """Build a PEP 427 wheel bundling multiple packages and extra files.

    Args:
        name: Distribution name for the bundled wheel.
        package_dirs: Sequence of ``(package_name, package_dir)`` pairs.
        dest: Output directory where the wheel archive will be written.
        version: Distribution version string embedded in metadata and filename.
        package_data: Optional mapping of dotted package names to data globs.
        extra_files: Optional ``(archive_path, raw_bytes)`` entries to bundle.
        allow_secret_like_files: Optional pinpoint opt-out patterns permitting
            non-secret files matching default secret patterns.

    Returns:
        Path to the created ``.whl`` file.

    """
    payload_entries, top_levels = _collect_multi_package_payload(
        package_dirs,
        package_data=package_data,
        extra_files=extra_files,
        allow_secret_like_files=allow_secret_like_files,
    )
    wheel_path = dest / get_wheel_filename(name, version)
    return _write_wheel_archive(wheel_path, name, version, payload_entries, top_levels)


def make_webcompy_app_package(
    dest: pathlib.Path,
    webcompy_package_dir: pathlib.Path,
    package_dir: pathlib.Path,
    app_version: str,
    bundled_deps: list[tuple[str, pathlib.Path]] | None = None,
    skip_webcompy: bool = False,
    exclude_rel_prefixes: Iterable[str] | None = None,
    allow_secret_like_files: Sequence[str] = (),
) -> pathlib.Path:
    """Build a content-hashed application wheel for browser deployment.

    Args:
        dest: Output directory where the wheel archive will be written.
        webcompy_package_dir: Root directory of the core ``webcompy`` package.
        package_dir: Root directory of the user application package.
        app_version: Caller version parameter kept for signature compatibility;
            unused because the emitted version is derived canonically from
            wheel contents.
        bundled_deps: Optional pure-Python dependencies as ``(name, path)`` pairs.
        skip_webcompy: When ``True``, omit the core ``webcompy`` package (split mode).
        exclude_rel_prefixes: Optional app-package-relative directory prefixes to
            exclude from package discovery and file collection.
        allow_secret_like_files: Optional pinpoint opt-out patterns permitting
            non-secret files matching default secret patterns.

    Returns:
        Path to the created ``{app}-0+sha.<hash8>-py3-none-any.whl`` file.

    """
    _ = app_version
    app_name = package_dir.name

    package_dirs: list[tuple[str, pathlib.Path]] = []
    if not skip_webcompy:
        package_dirs.append(("webcompy", webcompy_package_dir))
    package_dirs.append((app_name, package_dir))
    if bundled_deps:
        package_dirs.extend(bundled_deps)

    payload_entries, top_levels = _collect_multi_package_payload(
        package_dirs,
        exclude_target_name=app_name,
        exclude_rel_prefixes=exclude_rel_prefixes,
        allow_secret_like_files=allow_secret_like_files,
    )
    digest = _compute_canonical_wheel_hash(
        _normalize_name(app_name),
        payload_entries,
        top_levels,
        _write_wheel().encode("utf-8"),
    )
    hash_version = f"0+sha.{digest}"
    wheel_path = dest / get_wheel_filename(app_name, hash_version)
    return _write_wheel_archive(wheel_path, app_name, hash_version, payload_entries, top_levels)


def make_browser_webcompy_zip(
    webcompy_package_dir: pathlib.Path,
    dest: pathlib.Path,
    version: str = "",
    *,
    exclude_rel_prefixes: Iterable[str] | None = None,
) -> pathlib.Path:
    """Build a deterministic content-hashed ``.zip`` archive for the core ``webcompy`` package.

    Args:
        webcompy_package_dir: Root directory of the ``webcompy`` package.
        dest: Output directory where the zip archive will be written.
        version: Optional caller version parameter kept for signature
            compatibility with ``make_browser_webcompy_wheel()``; unused
            because the emitted version hash is derived canonically from
            payload contents.
        exclude_rel_prefixes: Optional package-relative POSIX directory
            prefixes to exclude when collecting files (for example, ``("ui",)``).

    Returns:
        Path to the created ``webcompy-0+sha.<hash8>.zip`` file.

    """
    _ = version
    packages = _discover_packages(webcompy_package_dir, exclude_rel_prefixes=exclude_rel_prefixes)
    files = _collect_package_files(
        webcompy_package_dir,
        packages,
        exclude_rel_prefixes=exclude_rel_prefixes,
    )
    payload_entries = sorted(
        ((arc_path, filepath.read_bytes()) for filepath, arc_path in files),
        key=lambda item: item[0],
    )
    digest = _compute_canonical_zip_hash(_normalize_name("webcompy"), payload_entries)
    hash_version = f"0+sha.{digest}"
    zip_path = dest / get_zip_filename("webcompy", hash_version)
    return _write_zip_archive(zip_path, payload_entries)


def make_worker_webcompy_zip(
    webcompy_package_dir: pathlib.Path,
    dest: pathlib.Path,
    *,
    include_ui: bool = False,
    version: str = "",
) -> pathlib.Path:
    """Build a deterministic content-hashed ``webcompy`` ``.zip`` archive for workers.

    When ``include_ui`` is ``False``, excludes ``webcompy/ui/`` and
    ``webcompy/flow/`` and emits ``webcompy_worker-0+sha.<hash8>.zip`` so
    non-UI and non-flow workers avoid downloading unused UI and flow modules
    while retaining ``webcompy/data/`` and core runtime code. When
    ``include_ui`` is ``True``, delegates to ``make_browser_webcompy_zip()``
    retaining both ``webcompy/ui/`` and ``webcompy/flow/``.

    Args:
        webcompy_package_dir: Root directory of the ``webcompy`` package.
        dest: Output directory where the zip archive will be written.
        include_ui: When ``True``, delegates to ``make_browser_webcompy_zip()``
            to keep ``webcompy/ui/`` and ``webcompy/flow/`` entries. Defaults
            to ``False``.
        version: Optional caller version parameter kept for compatibility.

    Returns:
        Path to the created ``webcompy_worker-0+sha.<hash8>.zip`` (or full
        ``webcompy-0+sha.<hash8>.zip`` when ``include_ui=True``).

    """
    _ = version
    if include_ui:
        return make_browser_webcompy_zip(webcompy_package_dir, dest, version)
    exclude_rel_prefixes = ("ui", "flow")
    packages = _discover_packages(webcompy_package_dir, exclude_rel_prefixes=exclude_rel_prefixes)
    files = _collect_package_files(
        webcompy_package_dir,
        packages,
        exclude_rel_prefixes=exclude_rel_prefixes,
    )
    payload_entries = sorted(
        ((arc_path, filepath.read_bytes()) for filepath, arc_path in files),
        key=lambda item: item[0],
    )
    dist_name = _normalize_name("webcompy_worker")
    digest = _compute_canonical_zip_hash(dist_name, payload_entries)
    hash_version = f"0+sha.{digest}"
    zip_path = dest / get_zip_filename(dist_name, hash_version)
    return _write_zip_archive(zip_path, payload_entries)


def make_webcompy_app_zip(
    dest: pathlib.Path,
    webcompy_package_dir: pathlib.Path,
    package_dir: pathlib.Path,
    app_version: str = "",
    bundled_deps: list[tuple[str, pathlib.Path]] | None = None,
    skip_webcompy: bool = False,
    exclude_rel_prefixes: Iterable[str] | None = None,
    allow_secret_like_files: Sequence[str] = (),
) -> pathlib.Path:
    """Build a deterministic content-hashed ``.zip`` archive for browser ``files`` boot.

    Args:
        dest: Output directory where the zip archive will be written.
        webcompy_package_dir: Root directory of the core ``webcompy`` package.
        package_dir: Root directory of the user application package.
        app_version: Optional caller version parameter kept for signature
            compatibility with ``make_webcompy_app_package()``; unused
            because the emitted version hash is derived canonically from
            payload contents.
        bundled_deps: Optional pure-Python dependencies as ``(name, path)`` pairs.
        skip_webcompy: When ``True``, omit the core ``webcompy`` package (split mode).
        exclude_rel_prefixes: Optional app-package-relative directory prefixes to
            exclude from package discovery and file collection.
        allow_secret_like_files: Optional pinpoint opt-out patterns permitting
            non-secret files matching default secret patterns.

    Returns:
        Path to the created ``{app}-0+sha.<hash8>.zip`` file.

    """
    _ = app_version
    app_name = package_dir.name

    package_dirs: list[tuple[str, pathlib.Path]] = []
    if not skip_webcompy:
        package_dirs.append(("webcompy", webcompy_package_dir))
    package_dirs.append((app_name, package_dir))
    if bundled_deps:
        package_dirs.extend(bundled_deps)

    payload_entries, _ = _collect_multi_package_payload(
        package_dirs,
        exclude_target_name=app_name,
        exclude_rel_prefixes=exclude_rel_prefixes,
        allow_secret_like_files=allow_secret_like_files,
    )
    digest = _compute_canonical_zip_hash(_normalize_name(app_name), payload_entries)
    hash_version = f"0+sha.{digest}"
    zip_path = dest / get_zip_filename(app_name, hash_version)
    return _write_zip_archive(zip_path, payload_entries)


def make_worker_deps_zip(
    dest: pathlib.Path,
    worker_slug: str,
    bundled_deps: Sequence[tuple[str, pathlib.Path]],
    allow_secret_like_files: Sequence[str] = (),
    *,
    exclude_webcompy_ui: bool = False,
) -> pathlib.Path | None:
    """Build a deterministic content-hashed ``.zip`` archive for worker dependencies.

    Args:
        dest: Output directory where the zip archive will be written.
        worker_slug: Sanitized worker identifier used in the archive name prefix.
        bundled_deps: Pure-Python dependency directories as ``(name, path)``
            pairs scoped strictly to the worker.
        allow_secret_like_files: Optional pinpoint opt-out patterns permitting
            non-secret files matching default secret patterns.
        exclude_webcompy_ui: When ``True`` and ``"webcompy"`` is present in
            ``bundled_deps``, exclude ``webcompy/ui/`` and ``webcompy/flow/``
            entries from the collected ``webcompy`` package.

    Returns:
        Path to the created ``worker_{slug}_deps-0+sha.<hash8>.zip`` file, or
        ``None`` if no payload files were discovered.

    """
    if not bundled_deps:
        return None
    has_webcompy = any(name == "webcompy" for name, _ in bundled_deps)
    payload_entries, _ = _collect_multi_package_payload(
        bundled_deps,
        exclude_target_name="webcompy" if (exclude_webcompy_ui and has_webcompy) else None,
        exclude_rel_prefixes=("ui", "flow") if (exclude_webcompy_ui and has_webcompy) else None,
        allow_secret_like_files=allow_secret_like_files,
    )
    if not payload_entries:
        return None
    dist_name = f"worker_{_normalize_name(worker_slug)}_deps"
    digest = _compute_canonical_zip_hash(dist_name, payload_entries)
    hash_version = f"0+sha.{digest}"
    zip_path = dest / get_zip_filename(dist_name, hash_version)
    return _write_zip_archive(zip_path, payload_entries)
