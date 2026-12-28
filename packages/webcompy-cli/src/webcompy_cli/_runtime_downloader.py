"""Download helpers for Pyodide runtime assets."""

from __future__ import annotations

import hashlib
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request

from webcompy_cli._pyodide_lock import PYODIDE_RUNTIME_URL_TEMPLATE

PYODIDE_RUNTIME_ASSETS = [
    "pyodide.mjs",
    "pyodide.asm.wasm",
    "pyodide.asm.mjs",
    "python_stdlib.zip",
    "pyodide-lock.json",
]


def get_pyodide_runtime_assets(pyodide_version: str) -> list[str]:
    """Return the Pyodide runtime asset filenames for a given Pyodide version.

    Pyodide 0.30+ and 314.x distribute the WebAssembly glue module as
    ``pyodide.asm.mjs`` rather than ``pyodide.asm.js``.

    Args:
        pyodide_version: Target Pyodide distribution version string.

    Returns:
        Ordered list of runtime asset filenames required for local serving.

    """
    match = re.match(r"^\s*(\d+)\.(\d+)", pyodide_version)
    major = int(match.group(1)) if match else 314
    minor = int(match.group(2)) if match else 0
    asm_entry = "pyodide.asm.js" if major == 0 and minor < 30 else "pyodide.asm.mjs"
    return [
        "pyodide.mjs",
        "pyodide.asm.wasm",
        asm_entry,
        "python_stdlib.zip",
        "pyodide-lock.json",
    ]


class RuntimeDownloadError(Exception):
    pass


def _sha256_of_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _urlopen_with_retry(
    url: str,
    *,
    timeout: float,
    max_attempts: int = 3,
    base_delay: float = 1.0,
) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "WebComPy/0.1"})
    for attempt in range(max_attempts):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            if e.code == 429 or 500 <= e.code <= 599:
                if attempt == max_attempts - 1:
                    raise
                e.close()
                time.sleep(base_delay * (2**attempt))
            else:
                raise
        except (urllib.error.URLError, TimeoutError, OSError):
            if attempt == max_attempts - 1:
                raise
            time.sleep(base_delay * (2**attempt))
    raise AssertionError("unreachable")


def _download_file(url: str, dest: pathlib.Path) -> bytes:
    try:
        data = _urlopen_with_retry(url, timeout=120)
    except (urllib.error.URLError, OSError, TimeoutError) as e:
        raise RuntimeDownloadError(f"Failed to download {url}: {e}. Ensure you have network access.") from e
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return data


def _get_cdn_package_files(lockfile) -> list[tuple[str, str]]:
    if lockfile is None:
        return []
    result: list[tuple[str, str]] = []
    seen_files: set[str] = set()
    for entry in lockfile.pure_python_packages.values():
        if (
            entry.in_pyodide_cdn
            and entry.pyodide_file_name
            and entry.pyodide_sha256
            and entry.pyodide_file_name not in seen_files
        ):
            seen_files.add(entry.pyodide_file_name)
            result.append((entry.pyodide_file_name, entry.pyodide_sha256))
    for worker_name in sorted(getattr(lockfile, "workers", {}) or {}):
        worker_entry = lockfile.workers[worker_name]
        for entry in worker_entry.pure_python_packages.values():
            if (
                entry.in_pyodide_cdn
                and entry.pyodide_file_name
                and entry.pyodide_sha256
                and entry.pyodide_file_name not in seen_files
            ):
                seen_files.add(entry.pyodide_file_name)
                result.append((entry.pyodide_file_name, entry.pyodide_sha256))
    return result


def download_runtime_assets(
    pyodide_version: str,
    modules_dir: pathlib.Path,
    dest_dir: pathlib.Path | None = None,
    lock_file: object = None,
) -> dict[str, tuple[pathlib.Path, str]]:
    """Download and cache local Pyodide runtime assets.

    Args:
        pyodide_version: Target Pyodide distribution version string.
        modules_dir: Application ``.webcompy_modules`` cache directory.
        dest_dir: Optional staging directory receiving copied bundle files.
        lock_file: Optional ``Lockfile`` providing CDN pure-Python wheel entries.

    Returns:
        Mapping of relative POSIX runtime asset paths to ``(path, sha256)``.

    """
    from webcompy_cli._lockfile import Lockfile

    results: dict[str, tuple[pathlib.Path, str]] = {}
    pyodide_cache_dir = modules_dir / "runtime-assets" / pyodide_version / "pyodide"
    pyodide_dest_dir = (dest_dir / "pyodide") if dest_dir is not None else pyodide_cache_dir

    for filename in get_pyodide_runtime_assets(pyodide_version):
        cached_path = pyodide_cache_dir / filename
        dest_path = pyodide_dest_dir / filename
        rel_path = f"pyodide/{filename}"

        if cached_path.is_file():
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            if dest_path != cached_path:
                dest_path.write_bytes(cached_path.read_bytes())
            sha256 = _sha256_of_file(dest_path)
            results[rel_path] = (dest_path, sha256)
            continue

        url = PYODIDE_RUNTIME_URL_TEMPLATE.format(pyodide_version=pyodide_version, filename=filename)
        data = _download_file(url, cached_path)
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        if dest_path != cached_path:
            dest_path.write_bytes(data)
        sha256 = hashlib.sha256(data).hexdigest()
        results[rel_path] = (dest_path, sha256)

    if isinstance(lock_file, Lockfile):
        from webcompy_cli._pyodide_downloader import download_pyodide_wheel
        from webcompy_cli._pyodide_lock import fetch_pyodide_lock

        pyodide_lock = fetch_pyodide_lock(pyodide_version, modules_dir)
        micropip_info = pyodide_lock.get("packages", {}).get("micropip", {})
        cdn_files = _get_cdn_package_files(lock_file)
        extra_files: list[tuple[str, str]] = []
        if micropip_info.get("file_name") and micropip_info.get("sha256"):
            extra_files.append((micropip_info["file_name"], micropip_info["sha256"]))
        for file_name, sha256_val in cdn_files + extra_files:
            try:
                wheel_path = download_pyodide_wheel(file_name, pyodide_version, sha256_val, modules_dir)
            except Exception as e:
                print(f"Warning: failed to download CDN wheel {file_name}: {e}", file=sys.stderr, flush=True)
                continue
            dest_path = pyodide_dest_dir / file_name
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            if dest_path != wheel_path:
                dest_path.write_bytes(wheel_path.read_bytes())
            sha256 = _sha256_of_file(dest_path)
            results[f"pyodide/{file_name}"] = (dest_path, sha256)

    return results
