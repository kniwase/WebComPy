from __future__ import annotations

import asyncio
import html as html_module
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig, boot_worker_app
from webcompy.components import define_component
from webcompy.elements import html
from webcompy.exception import WebComPyException
from webcompy.ports import InMemoryRemoteTransport
from webcompy_cli._build import BuildArtifacts
from webcompy_cli._pwa import precache_entries_for_artifacts
from webcompy_cli.config._pwa_config import PWAConfig
from webcompy_server._html import PYSCRIPT_BASE_URL, PYSCRIPT_VERSION, get_runtime_asset_prefix
from webcompy_testing import create_test_app, render_app_html


@define_component()
def SimpleRoot(context):
    return html.DIV({"class": "root"}, html.P({}, "hello hybrid"))


@define_component()
def DeclarativeRoot(context):
    return html.DIV(
        {"class": "hybrid-box"},
        html.BUTTON(
            {
                "id": "toggle-btn",
                "data-wc-state": "open=false;count=0;xss=</script>",
                "data-wc-local": "click:toggle:open",
                "data-wc-replay": "click",
                "data-wc-bind-attr": "aria-expanded=open?true:false",
                "data-wc-bind-class": "is-open=open",
            },
            "Toggle",
        ),
        html.SPAN(
            {
                "id": "status-label",
                "data-wc-id": "custom-status-id",
                "data-wc-bind-text": "open?Shown:Hidden",
            },
            "Hidden",
        ),
    )


def _extract_wc_manifest(html_str: str) -> dict[str, Any]:
    match = re.search(
        r'<script type="application/json" id="wc-manifest">(.*?)</script>',
        html_str,
        re.DOTALL,
    )
    assert match is not None, "Expected <script id='wc-manifest'> in hybrid HTML"
    raw = match.group(1).replace("<\\/", "</")
    return json.loads(raw)


def _extract_mpy_config(html_str: str) -> tuple[dict[str, Any], str]:
    match = re.search(
        r'<script type="mpy" config="([^"]+)">\n?(.*?)\n?</script>',
        html_str,
        re.DOTALL,
    )
    assert match is not None, "Expected <script type='mpy' config='...'> in hybrid HTML"
    return json.loads(html_module.unescape(match.group(1))), match.group(2)


class _SnapshotBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._counter = 1
        self._root: dict[str, Any] = {"t": 1, "id": "document", "tag": "document", "attrs": {}, "children": []}
        self._stack: list[dict[str, Any]] = [self._root]

    def _next_id(self, attrs_dict: dict[str, str]) -> str:
        raw_wc = attrs_dict.get("data-wc-id", "").strip()
        if raw_wc:
            return raw_wc
        nid = f"s{self._counter}"
        self._counter += 1
        return nid

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = {k: ("" if v is None else v) for k, v in attrs}
        node: dict[str, Any] = {
            "t": 1,
            "id": self._next_id(attrs_dict),
            "tag": tag.lower(),
            "attrs": attrs_dict,
            "children": [],
        }
        self._stack[-1]["children"].append(node)
        if tag.lower() not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source"}:
            self._stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = {k: ("" if v is None else v) for k, v in attrs}
        self._stack[-1]["children"].append(
            {
                "t": 1,
                "id": self._next_id(attrs_dict),
                "tag": tag.lower(),
                "attrs": attrs_dict,
                "children": [],
            }
        )

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        for idx in range(len(self._stack) - 1, 0, -1):
            if self._stack[idx]["tag"] == tag_lower:
                del self._stack[idx:]
                return

    def handle_data(self, data: str) -> None:
        if not data:
            return
        children = self._stack[-1]["children"]
        if children and children[-1]["t"] == 3:
            children[-1]["text"] += data
            return
        nid = f"s{self._counter}"
        self._counter += 1
        children.append({"t": 3, "id": nid, "text": data})


def _find_by_id(node: dict[str, Any], target_id: str) -> dict[str, Any] | None:
    if node.get("t") == 1 and node.get("attrs", {}).get("id") == target_id:
        return node
    for child in node.get("children", ()):
        if isinstance(child, dict):
            found = _find_by_id(child, target_id)
            if found is not None:
                return found
    return None


def _find_tag(node: dict[str, Any], tag: str) -> dict[str, Any] | None:
    if node.get("t") == 1 and node.get("tag") == tag:
        return node
    for child in node.get("children", ()):
        if isinstance(child, dict):
            found = _find_tag(child, tag)
            if found is not None:
                return found
    return None


class TestGenerateHtmlPyodideParity:
    @pytest.mark.parametrize("runtime_serving", ["cdn", "local"])
    @pytest.mark.parametrize("prerender", [False, True])
    def test_pyodide_mode_byte_identical_to_default(self, runtime_serving: str, prerender: bool):
        app_default = create_test_app(root_component=SimpleRoot)
        app_explicit = create_test_app(root_component=SimpleRoot)
        kwargs: dict[str, Any] = {
            "app_package_name": "my_app",
            "dev_mode": False,
            "prerender": prerender,
            "wheel_filename": "my_app-0+sha.11112222-py3-none-any.whl",
            "extra_wheel_filenames": ["webcompy-0+sha.33334444-py3-none-any.whl"],
            "pyodide_package_names": ["numpy"],
            "runtime_serving": runtime_serving,
            "runtime_asset_files": [
                "core.js",
                "core.css",
                "core-chunk1.js",
                "pyodide/pyodide.mjs",
                "pyodide/pyodide.asm.mjs",
                "pyodide/pyodide.asm.wasm",
                "pyodide/python_stdlib.zip",
            ],
            "worker_scripts": {"calc": "calc-deadbeef.py"},
        }
        default_html = render_app_html(app_default, **kwargs)
        explicit_html = render_app_html(app_explicit, **kwargs, runtime_mode="pyodide")
        assert explicit_html == default_html
        assert '<script type="py"' in explicit_html
        assert '<script type="mpy"' not in explicit_html
        assert 'id="wc-manifest"' not in explicit_html
        assert "window.__wcp_js_gate" not in explicit_html
        assert "FIXED_CEILING" in explicit_html


class TestGenerateHtmlHybridPreloadsAndValidation:
    def test_hybrid_mode_requires_mpy_and_app_worker_names(self):
        app = create_test_app(root_component=SimpleRoot)
        with pytest.raises(WebComPyException, match="mpy_wheel_filename and app_worker_script"):
            render_app_html(
                app,
                app_package_name="my_app",
                dev_mode=False,
                prerender=True,
                wheel_filename="my_app-0+sha.11112222-py3-none-any.whl",
                runtime_mode="micropython-worker",
            )

    def test_invalid_runtime_mode_rejected(self):
        app = create_test_app(root_component=SimpleRoot)
        with pytest.raises(WebComPyException, match="Invalid runtime_mode"):
            render_app_html(
                app,
                app_package_name="my_app",
                dev_mode=False,
                prerender=False,
                wheel_filename="my_app-0+sha.11112222-py3-none-any.whl",
                runtime_mode="unknown",
            )

    def test_local_hybrid_head_preloads_only_phase1_micropython_assets(self):
        app = create_test_app(root_component=SimpleRoot, base_url="/sub/")
        html_str = render_app_html(
            app,
            app_package_name="my_app",
            dev_mode=False,
            prerender=True,
            wheel_filename="my_app-0+sha.11112222-py3-none-any.whl",
            extra_wheel_filenames=["webcompy-0+sha.33334444-py3-none-any.whl"],
            runtime_serving="local",
            runtime_asset_files=[
                "core.js",
                "core.css",
                "core-7nKZylPm.js",
                "mpy-BC-zLHrK.js",
                "pyodide-1234.js",
                "micropython/micropython.mjs",
                "micropython/micropython.wasm",
                "pyodide/pyodide.mjs",
                "pyodide/pyodide.asm.mjs",
                "pyodide/pyodide.asm.wasm",
                "pyodide/python_stdlib.zip",
            ],
            runtime_mode="micropython-worker",
            mpy_wheel_filename="webcompy_mpy-0+sha.12345678.zip",
            app_worker_script="_wc_app_worker-abcdef01.py",
        )
        head = html_str.split("</head>")[0]
        prefix = f"/sub/{get_runtime_asset_prefix(PYSCRIPT_VERSION)}"
        assert f'<link rel="modulepreload" href="{prefix}/core.js">' in head
        assert f'<link rel="modulepreload" href="{prefix}/core-7nKZylPm.js">' in head
        assert f'<link rel="modulepreload" href="{prefix}/mpy-BC-zLHrK.js">' in head
        assert f'<link rel="modulepreload" href="{prefix}/micropython/micropython.mjs">' in head
        assert (
            f'<link rel="preload" href="{prefix}/micropython/micropython.wasm" as="fetch" crossorigin="anonymous">'
            in head
        )
        assert (
            '<link rel="preload" href="/sub/_webcompy-app-package/webcompy_mpy-0+sha.12345678.zip" '
            'as="fetch" crossorigin="anonymous">' in head
        )
        assert "pyodide.asm.wasm" not in head
        assert "python_stdlib.zip" not in head
        assert "pyodide.mjs" not in head
        assert "pyodide-1234.js" not in head
        assert "my_app-0+sha.11112222-py3-none-any.whl" not in head
        assert "webcompy-0+sha.33334444-py3-none-any.whl" not in head

    def test_cdn_hybrid_head_preloads_phase1_assets_without_chunk_guessing(self):
        app = create_test_app(root_component=SimpleRoot)
        html_str = render_app_html(
            app,
            app_package_name="my_app",
            dev_mode=False,
            prerender=True,
            wheel_filename="my_app-0+sha.11112222.zip",
            runtime_serving="cdn",
            runtime_mode="micropython-worker",
            mpy_wheel_filename="webcompy_mpy-0+sha.12345678.zip",
            app_worker_script="_wc_app_worker-abcdef01.py",
        )
        head = html_str.split("</head>")[0]
        assert f'<link rel="modulepreload" href="{PYSCRIPT_BASE_URL}/core.js">' in head
        assert f"{PYSCRIPT_BASE_URL}/micropython/" not in head
        assert (
            '<link rel="preload" href="/_webcompy-app-package/webcompy_mpy-0+sha.12345678.zip" '
            'as="fetch" crossorigin="anonymous">' in head
        )
        assert "my_app-0+sha.11112222.zip" not in head


class TestGenerateHtmlHybridLoadingAndJsGate:
    def test_inline_js_loading_controller_omitted_and_js_gate_emitted_without_eval(self):
        app = create_test_app(root_component=SimpleRoot)
        html_str = render_app_html(
            app,
            app_package_name="my_app",
            dev_mode=False,
            prerender=True,
            wheel_filename="my_app-0+sha.11112222.zip",
            runtime_mode="micropython-worker",
            mpy_wheel_filename="webcompy_mpy-0+sha.12345678.zip",
            app_worker_script="_wc_app_worker-abcdef01.py",
        )
        assert 'id="webcompy-loading"' in html_str
        assert 'data-wc-fade="250"' in html_str
        assert "--wc-delay:350ms" in html_str
        assert "FIXED_CEILING" not in html_str
        assert "resetWatchdog" not in html_str
        assert "window.__wcp_js_gate=" in html_str
        assert "eval(" not in html_str
        assert "new Function" not in html_str


class TestGenerateHtmlHybridManifestAndLoader:
    def test_declarative_wc_manifest_and_mpy_bootstrap(self):
        app = create_test_app(
            root_component=DeclarativeRoot,
            base_url="/app/",
            loading={"stages": True, "timeout_seconds": 15, "fade_out_ms": 120},
        )
        html_str = render_app_html(
            app,
            app_package_name="my_app",
            dev_mode=False,
            prerender=True,
            wheel_filename="my_app-0+sha.11112222-py3-none-any.whl",
            extra_wheel_filenames=["webcompy-0+sha.33334444-py3-none-any.whl"],
            pyodide_package_names=["numpy"],
            runtime_serving="local",
            runtime_asset_files=["core.js", "core.css", "micropython/micropython.mjs", "micropython/micropython.wasm"],
            worker_scripts={"calc": "calc-99887766.py"},
            runtime_mode="micropython-worker",
            mpy_wheel_filename="webcompy_mpy-0+sha.12345678.zip",
            app_worker_script="_wc_app_worker-abcdef01.py",
            app_var="custom_app",
        )
        assert '<script type="py"' not in html_str
        assert 'id="toggle-btn"' in html_str
        assert 'data-wc-id="wc-1"' in html_str
        assert 'data-wc-id="custom-status-id"' in html_str

        raw_manifest_match = re.search(
            r'<script type="application/json" id="wc-manifest">(.*?)</script>',
            html_str,
            re.DOTALL,
        )
        assert raw_manifest_match is not None
        assert "</script>" not in raw_manifest_match.group(1)

        manifest = _extract_wc_manifest(html_str)
        assert manifest["v"] == 1
        assert manifest["states"] == {"open": False, "count": 0, "xss": "</script>"}

        bindings = manifest["bindings"]
        assert {
            "node_id": "wc-1",
            "state": "open",
            "kind": "attr",
            "target": "aria-expanded",
            "true_val": "true",
            "false_val": "false",
        } in bindings
        assert {"node_id": "wc-1", "state": "open", "kind": "class", "target": "is-open"} in bindings
        assert {
            "node_id": "custom-status-id",
            "state": "open",
            "kind": "text",
            "target": "",
            "true_val": "Shown",
            "false_val": "Hidden",
        } in bindings

        listeners = manifest["listeners"]
        assert len(listeners) == 1
        assert listeners[0] == {
            "node_id": "wc-1",
            "event": "click",
            "mode": "local",
            "action": ["toggle", "open"],
            "also_replay": True,
        }

        app_worker = manifest["app_worker"]
        assert app_worker["script"] == "/app/_webcompy-worker/_wc_app_worker-abcdef01.py"
        assert app_worker["selector"] == "#webcompy-app"
        assert app_worker["app_var"] == "custom_app"
        assert app_worker["config"]["packages"] == [
            "/app/_webcompy-app-package/webcompy-0+sha.33334444-py3-none-any.whl",
            "/app/_webcompy-app-package/my_app-0+sha.11112222-py3-none-any.whl",
            "numpy",
        ]
        prefix = get_runtime_asset_prefix(PYSCRIPT_VERSION)
        assert app_worker["config"]["interpreter"] == f"/app/{prefix}/pyodide/pyodide.mjs"
        assert app_worker["config"]["lockFileURL"] == f"/app/{prefix}/pyodide/pyodide-lock.json"

        loading = manifest["loading"]
        assert loading["timeout_seconds"] == 15
        assert loading["fade_out_ms"] == 120
        assert loading["selector"] == "#webcompy-app"
        assert loading["stages"] is True
        assert "messages" in loading

        meta_match = re.search(r'<meta name="webcompy-workers" content="([^"]+)">', html_str)
        assert meta_match is not None
        worker_meta = json.loads(html_module.unescape(meta_match.group(1)))
        assert worker_meta == {"calc": "/app/_webcompy-worker/calc-99887766.py"}
        assert "__app__" not in worker_meta

        mpy_cfg, mpy_script = _extract_mpy_config(html_str)
        assert mpy_cfg["files"] == {"/app/_webcompy-app-package/webcompy_mpy-0+sha.12345678.zip": "./*"}
        assert "packages" not in mpy_cfg
        assert "micropip" not in json.dumps(mpy_cfg)
        assert mpy_cfg["interpreter"] == f"/app/{prefix}/micropython/micropython.mjs"
        assert "boot_hybrid_main()" in mpy_script

    def test_cdn_mpy_config_omits_local_interpreter(self):
        app = create_test_app(root_component=SimpleRoot)
        html_str = render_app_html(
            app,
            app_package_name="my_app",
            dev_mode=False,
            prerender=False,
            wheel_filename="my_app-0+sha.11112222.zip",
            runtime_serving="cdn",
            runtime_mode="micropython-worker",
            mpy_wheel_filename="webcompy_mpy-0+sha.12345678.zip",
            app_worker_script="_wc_app_worker-abcdef01.py",
        )
        mpy_cfg, _ = _extract_mpy_config(html_str)
        assert mpy_cfg == {"files": {"/_webcompy-app-package/webcompy_mpy-0+sha.12345678.zip": "./*"}}


class TestHybridHydrationZeroMismatches:
    def test_worker_context_hydrates_ssr_elements_with_data_wc_id_and_zero_mismatches(self):
        ssr_app = create_test_app(root_component=DeclarativeRoot)
        html_str = render_app_html(
            ssr_app,
            app_package_name="my_app",
            dev_mode=False,
            prerender=True,
            wheel_filename="my_app-0+sha.11112222.zip",
            runtime_mode="micropython-worker",
            mpy_wheel_filename="webcompy_mpy-0+sha.12345678.zip",
            app_worker_script="_wc_app_worker-abcdef01.py",
        )

        parser = _SnapshotBuilder()
        parser.feed(html_str)
        parser.close()
        head_node = _find_tag(parser._root, "head")
        mount_node = _find_by_id(parser._root, "webcompy-app")
        data_node = _find_by_id(parser._root, "__webcompy_data__")
        assert head_node is not None
        assert mount_node is not None
        hydration_data = (
            "".join(c.get("text", "") for c in data_node.get("children", []) if c.get("t") == 3)
            if data_node is not None
            else None
        )
        boot_payload = {
            "type": "boot_app",
            "v": 1,
            "head_snapshot": head_node.get("children", []),
            "snapshot": mount_node,
            "hydration_data": hydration_data,
            "cookie_header": "",
            "location": {"pathname": "/", "search": "", "hash": "", "state": None},
            "local_states": {},
        }

        async def _hydrate() -> tuple[list[Any], list[dict[str, Any]], str | None]:
            worker_app = WebComPyApp(root_component=DeclarativeRoot, config=WebComPyAppConfig())
            transport = InMemoryRemoteTransport()
            ctx = await boot_worker_app(worker_app, transport, boot_payload=boot_payload)
            records = list(ctx.hydration_report)
            sent = list(transport.sent_messages)
            btn = ctx.dom_port.query_selector("#toggle-btn")
            btn_wc_id = btn.getAttribute("data-wc-id") if btn is not None else None
            ctx.dispose()
            return records, sent, btn_wc_id

        records, sent, btn_wc_id = asyncio.run(_hydrate())
        assert records == []
        assert btn_wc_id == "wc-1"
        assert sent[-1] == {"type": "hydrated", "mismatches": 0}
        patch_ops = [op for msg in sent if msg.get("type") == "patch" for op in [msg.get("jsonl", "")]]
        assert "data-wc-id" not in "\n".join(patch_ops)


class TestHybridPwaPrecacheDeferral:
    def test_pwa_auto_defers_micropython_runtime_but_includes_mpy_zip_and_app_worker(self, tmp_path: Path):
        dist_dir = tmp_path / "dist"
        runtime_prefix = get_runtime_asset_prefix(PYSCRIPT_VERSION)
        micropython_mjs = tmp_path / "cache" / "micropython.mjs"
        micropython_wasm = tmp_path / "cache" / "micropython.wasm"
        micropython_mjs.parent.mkdir(parents=True)
        micropython_mjs.write_text("export default {}", encoding="utf-8")
        micropython_wasm.write_bytes(b"\x00asm\x01\x00\x00\x00")

        for rel, content in [
            ("index.html", "<html></html>"),
            ("_webcompy-app-package/webcompy_mpy-0+sha.12345678.zip", b"zipbytes"),
            ("_webcompy-worker/_wc_app_worker-abcdef01.py", "run_app_worker(app)\n"),
            (f"{runtime_prefix}/micropython/micropython.mjs", "export default {}"),
            (f"{runtime_prefix}/micropython/micropython.wasm", b"\x00asm\x01\x00\x00\x00"),
        ]:
            target = dist_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, bytes):
                target.write_bytes(content)
            else:
                target.write_text(content, encoding="utf-8")

        artifacts = BuildArtifacts(
            app_version="0.1.0",
            wheel_filename="my_app-0+sha.11112222.zip",
            fw_wheel_filename="",
            extra_wheel_filenames=None,
            app_package_files={"webcompy_mpy-0+sha.12345678.zip": (b"zipbytes", "application/zip")},
            pyodide_package_names=[],
            wasm_local_urls=None,
            wasm_asset_files=None,
            lockfile_url=None,
            runtime_serving="local",
            runtime_asset_files={
                "micropython/micropython.mjs": micropython_mjs,
                "micropython/micropython.wasm": micropython_wasm,
            },
            runtime_mode="micropython-worker",
            mpy_wheel_filename="webcompy_mpy-0+sha.12345678.zip",
            app_worker_script="_wc_app_worker-abcdef01.py",
        )

        auto_entries = precache_entries_for_artifacts(
            PWAConfig(enabled=True, precache="auto", precache_runtime=False),
            artifacts,
            dist_dir=dist_dir,
        )
        assert "_webcompy-app-package/webcompy_mpy-0+sha.12345678.zip" in auto_entries
        assert "_webcompy-worker/_wc_app_worker-abcdef01.py" in auto_entries
        assert f"{runtime_prefix}/micropython/micropython.mjs" not in auto_entries
        assert f"{runtime_prefix}/micropython/micropython.wasm" not in auto_entries

        runtime_entries = precache_entries_for_artifacts(
            PWAConfig(enabled=True, precache="auto", precache_runtime=True),
            artifacts,
            dist_dir=dist_dir,
        )
        assert f"{runtime_prefix}/micropython/micropython.mjs" in runtime_entries
        assert f"{runtime_prefix}/micropython/micropython.wasm" in runtime_entries


def test_wc_manifest_preserves_lazy_static_subtrees_without_wc_attrs() -> None:
    from webcompy_server._html import _extract_wc_manifest as extract_wc_manifest
    from webcompy_server.ports._virtual_dom import VirtualDOMNode

    root = VirtualDOMNode("html")
    body = VirtualDOMNode("body")
    mount = VirtualDOMNode("div")
    mount.setAttribute("id", "webcompy-app")

    lazy_static = VirtualDOMNode("pre")
    lazy_static._lazy_inner_html = "<code><span>hello world</span></code>"

    lazy_with_wc = VirtualDOMNode("div")
    lazy_with_wc._lazy_inner_html = '<button data-wc-state="flag=false" data-wc-local="toggle:flag">Hi</button>'

    mount.appendChild(lazy_static)
    mount.appendChild(lazy_with_wc)
    body.appendChild(mount)
    root.appendChild(body)

    manifest = extract_wc_manifest(
        root,
        "webcompy-app",
        app_worker_spec={"script": "/_webcompy-worker/app.py", "selector": "#webcompy-app", "config": {}},
        loading_spec={"stages": [], "timeout_seconds": 30, "fade_out_ms": 200, "selector": "#webcompy-app"},
    )

    assert lazy_static._lazy_inner_html == "<code><span>hello world</span></code>"
    assert lazy_static._children == []
    assert lazy_with_wc._lazy_inner_html is None
    assert len(lazy_with_wc._children) == 1
    assert manifest["states"] == {"flag": False}
    assert any(listener["action"] == ["toggle", "flag"] for listener in manifest["listeners"])


def test_parse_wc_listeners_preserves_colons_in_shorthand_set_values() -> None:
    from webcompy_server._html import _parse_wc_listeners

    listeners: list[dict[str, Any]] = []
    _parse_wc_listeners(
        "set:url:https://example.com/a:b;set:time:12:34:56;click:set:explicit:https://webcompy.net:8080",
        None,
        "el-1",
        listeners,
    )

    assert [entry["action"] for entry in listeners] == [
        ["set", "url", "https://example.com/a:b"],
        ["set", "time", "12:34:56"],
        ["set", "explicit", "https://webcompy.net:8080"],
    ]
    assert [entry["event"] for entry in listeners] == ["click", "click", "click"]


def test_js_gate_script_contains_phase4_csp_safe_helpers() -> None:
    import shutil
    import subprocess

    from webcompy_server._html import _WCP_JS_GATE_SCRIPT

    assert "eval(" not in _WCP_JS_GATE_SCRIPT
    assert "new Function" not in _WCP_JS_GATE_SCRIPT
    for name in (
        "same:",
        "defineCustomElement:",
        "getDefinedCustomElements:",
        "triggerDownload:",
        "writeClipboard:",
        "postWithFiles:",
        "Reflect.construct(HTMLElement",
    ):
        assert name in _WCP_JS_GATE_SCRIPT

    node_bin = shutil.which("node")
    if node_bin is None:
        return

    harness = (
        "const registry = new Map();"
        "class FakeHTMLElement { constructor() {} }"
        "class FakeBlob { constructor(parts, opts) { this.parts = parts; this.type = opts.type; } }"
        "const createdAnchor = { style: {}, clicked: false, removed: false, click() { this.clicked = true; }, remove() { this.removed = true; } };"
        "const sent = [];"
        "const fakePort = { postMessage(m) { sent.push(m); } };"
        "global.window = global;"
        "global.HTMLElement = FakeHTMLElement;"
        "global.customElements = { get(n) { return registry.get(n); }, define(n, c) { registry.set(n, c); } };"
        "const revoked = []; const timers = [];"
        "global.setTimeout = (fn, ms) => { timers.push([fn, ms]); return timers.length; };"
        "global.Blob = FakeBlob;"
        "global.URL = { createObjectURL() { return 'blob:fake-1'; }, revokeObjectURL(u) { revoked.push(u); } };"
        "global.document = { body: { appendChild() {} }, createElement() { return createdAnchor; }, querySelectorAll() { return [{ tagName: 'EXT-WIDGET' }]; } };"
        "Object.defineProperty(global, 'navigator', { value: { clipboard: { writeText(t) { return Promise.resolve(t); } } }, configurable: true });"
        "registry.set('ext-widget', class Ext {});\n" + _WCP_JS_GATE_SCRIPT + "\n"
        "(async () => {"
        "  const g = window.__wcp_js_gate;"
        "  const obj = { x: 1 };"
        "  if (g.same(obj, obj) !== true || g.same(obj, { x: 1 }) !== false) throw new Error('same failed');"
        "  const d1 = g.defineCustomElement('my-card', ['tone']);"
        "  if (d1[0] !== true || d1[1] !== true) throw new Error('define failed');"
        "  const d2 = g.defineCustomElement('my-card', ['tone']);"
        "  if (d2[0] !== true || d2[1] !== false) throw new Error('reuse failed');"
        "  const d3 = g.defineCustomElement('my-card', ['other']);"
        "  if (d3[0] !== false) throw new Error('conflict did not fail');"
        "  const dce = g.getDefinedCustomElements(document);"
        "  if (!dce[0] || JSON.stringify(dce[1]['my-card']) !== '[\"tone\"]' || dce[1]['ext-widget'] !== null) throw new Error('dce failed: ' + JSON.stringify(dce));"
        "  const dl = g.triggerDownload(new Uint8Array([1, 2]).buffer, 'out.bin', 'application/octet-stream');"
        "  if (!dl[0] || !createdAnchor.clicked || createdAnchor.download !== 'out.bin') throw new Error('download failed');"
        "  if (timers.length !== 1 || timers[0][1] !== 60000) throw new Error('revoke timer missing');"
        "  timers[0][0]();"
        "  if (revoked[0] !== 'blob:fake-1') throw new Error('revoke not called');"
        "  let clipRes = null;"
        "  g.writeClipboard('hi', (ok, err) => { clipRes = [ok, err]; });"
        "  await Promise.resolve();"
        "  if (!clipRes || clipRes[0] !== true) throw new Error('clipboard failed');"
        "  const f1 = { name: 'a.txt', size: 4 };"
        "  g.postWithFiles(fakePort, { type: 'ev', ev: {} }, [f1]);"
        "  if (sent.length !== 1 || sent[0].ev.files[0] !== f1) throw new Error('postWithFiles failed');"
        "  console.log('JS_GATE_OK');"
        "})().catch((e) => { console.error(e); process.exit(1); });"
    )
    proc = subprocess.run([node_bin, "-e", harness], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"Node check failed:\nstdout={proc.stdout}\nstderr={proc.stderr}"
    assert "JS_GATE_OK" in proc.stdout
