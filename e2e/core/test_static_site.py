import json
import pathlib
import re
import zipfile

import pytest

E2E_DIR = pathlib.Path(__file__).parent

_WHEEL_FILENAME_RE = re.compile(r"\w+-0\+sha\.[0-9a-f]{8}\.zip")


@pytest.mark.e2e
class TestStaticSiteWheelFilename:
    def test_wheel_filename_has_content_hash(self, static_site, runtime_mode):
        dist_dir, wheel_file, _app_name = static_site

        assert _WHEEL_FILENAME_RE.match(wheel_file.name), (
            f"Archive filename {wheel_file.name!r} does not match content-hash pattern"
        )

        html_path = dist_dir / "index.html"
        assert html_path.exists()
        html_content = html_path.read_text(encoding="utf-8")
        assert f"_webcompy-app-package/{wheel_file.name}" in html_content, (
            f"Archive filename {wheel_file.name!r} not found in HTML. "
            f"Expected URL containing '_webcompy-app-package/{wheel_file.name}'"
        )
        if runtime_mode == "micropython-worker":
            manifest_match = re.search(
                r'<script type="application/json" id="wc-manifest">(.*?)</script>',
                html_content,
                re.DOTALL,
            )
            assert manifest_match is not None
            manifest = json.loads(manifest_match.group(1).replace("<\\/", "</"))
            assert "packages" not in manifest["app_worker"]["config"]
            assert manifest["app_worker"]["config"]["files"] == {f"/_webcompy-app-package/{wheel_file.name}": "./*"}
            mpy_match = re.search(r'<script type="mpy" config="([^"]+)">', html_content)
            assert mpy_match is not None
            mpy_cfg = json.loads(mpy_match.group(1).replace("&quot;", '"'))
            assert "packages" not in mpy_cfg
            assert any(k.startswith("/_webcompy-app-package/webcompy_mpy-0+sha.") for k in mpy_cfg["files"])
        else:
            match = re.search(r'config="([^"]+)"', html_content)
            assert match is not None
            config = json.loads(match.group(1).replace("&quot;", '"'))
            assert "packages" not in config
            assert config["files"] == {f"/_webcompy-app-package/{wheel_file.name}": "./*"}

    def test_wheel_is_valid_zip(self, static_site):
        _, wheel_file, _ = static_site
        assert zipfile.is_zipfile(wheel_file), f"Archive file is not a valid zip: {wheel_file}"


@pytest.mark.e2e
class TestSplitModeWheelFilenames:
    def test_both_wheels_have_content_hash(self, split_static_site, runtime_mode):
        _dist_dir, _app_wheel, _framework_wheel, _app_name, all_wheels = split_static_site
        expected_count = 3 if runtime_mode == "micropython-worker" else 2
        assert len(all_wheels) == expected_count
        for wf in all_wheels:
            assert _WHEEL_FILENAME_RE.match(wf.name), f"Archive {wf.name!r} does not match content-hash pattern"

    def test_framework_wheel_in_html(self, split_static_site):
        dist_dir, _app_wheel, framework_wheel, _app_name, _all_wheels = split_static_site
        html_content = (dist_dir / "index.html").read_text(encoding="utf-8")
        assert f"_webcompy-app-package/{framework_wheel.name}" in html_content

    def test_app_wheel_in_html(self, split_static_site):
        dist_dir, app_wheel, _framework_wheel, _app_name, _all_wheels = split_static_site
        html_content = (dist_dir / "index.html").read_text(encoding="utf-8")
        assert f"_webcompy-app-package/{app_wheel.name}" in html_content

    def test_framework_wheel_before_app_wheel_in_packages(self, split_static_site, runtime_mode):
        dist_dir, app_wheel, framework_wheel, _app_name, _all_wheels = split_static_site
        html_content = (dist_dir / "index.html").read_text(encoding="utf-8")
        fw_url = f"_webcompy-app-package/{framework_wheel.name}"
        app_url = f"_webcompy-app-package/{app_wheel.name}"
        fw_idx = html_content.index(fw_url)
        app_idx = html_content.index(app_url)
        assert fw_idx < app_idx, (
            f"Framework archive ({fw_url}) at index {fw_idx} should appear before "
            f"app archive ({app_url}) at index {app_idx}"
        )
        if runtime_mode == "micropython-worker":
            manifest_match = re.search(
                r'<script type="application/json" id="wc-manifest">(.*?)</script>',
                html_content,
                re.DOTALL,
            )
            assert manifest_match is not None
            manifest = json.loads(manifest_match.group(1).replace("<\\/", "</"))
            config = manifest["app_worker"]["config"]
            assert "packages" not in config
            assert config["files"] == {
                f"/{fw_url}": "./_wc_fw/*",
                f"/{app_url}": "./_wc_app/*",
            }
            mpy_match = re.search(r'<script type="mpy" config="([^"]+)">', html_content)
            assert mpy_match is not None
            mpy_cfg = json.loads(mpy_match.group(1).replace("&quot;", '"'))
            assert any(k.startswith("/_webcompy-app-package/webcompy_mpy-0+sha.") for k in mpy_cfg["files"])
        else:
            match = re.search(r'config="([^"]+)"', html_content)
            assert match is not None
            config = json.loads(match.group(1).replace("&quot;", '"'))
            assert "packages" not in config
            assert config["files"] == {
                f"/{fw_url}": "./_wc_fw/*",
                f"/{app_url}": "./_wc_app/*",
            }

    def test_all_wheels_are_valid_zips(self, split_static_site):
        _dist_dir, _app_wheel, _framework_wheel, _app_name, all_wheels = split_static_site
        for wf in all_wheels:
            assert zipfile.is_zipfile(wf), f"Not a valid zip: {wf.name}"


@pytest.mark.e2e
def test_static_site_files_boot_zero_micropip_and_zero_preload_warnings(page, static_server, console_messages):
    from e2e.core.conftest import _wait_for_pyscript_init

    requested_urls: list[str] = []
    page.on("request", lambda req: requested_urls.append(req.url))

    page.goto(static_server)
    _wait_for_pyscript_init(page, console_messages)

    micropip_requests = [u for u in requested_urls if "micropip" in u or "packaging" in u]
    assert micropip_requests == [], f"Unexpected micropip/packaging requests: {micropip_requests}"

    preload_warnings = [m.text for m in console_messages if "preloaded using link preload" in m.text]
    assert preload_warnings == [], f"Unused preload console warnings: {preload_warnings}"
