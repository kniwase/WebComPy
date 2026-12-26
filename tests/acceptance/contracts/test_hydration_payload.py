from __future__ import annotations

import base64
import html as html_module
import json
import zlib

import pytest

from webcompy.components import define_component
from webcompy.elements import raw as html
from webcompy.signal import use_state
from webcompy_testing import create_test_app, render_app_html


def _decode_payload(html_str: str) -> tuple[dict, dict]:
    marker = 'id="__webcompy_data__">'
    start = html_str.index(marker) + len(marker)
    end = html_str.index("</script>", start)
    outer = json.loads(html_module.unescape(html_str[start:end]))
    if outer.get("__webcompy_compressed__"):
        inner = json.loads(zlib.decompress(base64.b64decode(outer["data"])).decode("utf-8"))
        return outer, inner
    return outer, outer


def _render_threshold_payload(threshold, blob_size: int) -> tuple[dict, dict]:
    @define_component()
    def ThresholdRoot(context):
        use_state(lambda: {"blob": "x" * blob_size})
        return html.DIV({}, "threshold")

    config_overrides = {} if threshold is _SENTINEL else {"compression_threshold": threshold}
    app = create_test_app(root_component=ThresholdRoot, **config_overrides)
    html_str = render_app_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
    )
    return _decode_payload(html_str)


_SENTINEL = object()


class TestCollectTransferDataCompressionThreshold:
    @pytest.mark.spec("TEST-HYDRATE-012")
    def test_collect_transfer_data_reads_none_threshold_from_app_config(self):
        outer, payload = _render_threshold_payload(None, blob_size=5000)
        assert outer.get("__webcompy_compressed__") is not True
        assert payload["__webcompy_transfer_version__"] == 3
        assert payload["signals"]
        assert "__webcompy_compressed__" not in payload

    @pytest.mark.spec("TEST-HYDRATE-012")
    def test_collect_transfer_data_reads_zero_threshold_from_app_config(self):
        outer, payload = _render_threshold_payload(0, blob_size=5000)
        assert outer.get("__webcompy_compressed__") is not True
        assert payload["__webcompy_transfer_version__"] == 3
        assert payload["signals"]
        assert "__webcompy_compressed__" not in payload

    @pytest.mark.spec("TEST-HYDRATE-012")
    def test_collect_transfer_data_reads_custom_threshold_from_app_config(self):
        # A ~3 KB payload stays plain under a 4096 threshold but compresses
        # under 1024, proving the configured value (not the default) applies.
        custom_outer, custom = _render_threshold_payload(4096, blob_size=3000)
        assert custom_outer.get("__webcompy_compressed__") is not True
        assert custom["__webcompy_transfer_version__"] == 3
        assert "__webcompy_compressed__" not in custom

        default_outer, default_sized = _render_threshold_payload(1024, blob_size=3000)
        assert default_outer.get("__webcompy_compressed__") is True
        assert default_sized["__webcompy_transfer_version__"] == 3
        assert default_sized["signals"]

    @pytest.mark.spec("TEST-HYDRATE-012")
    def test_collect_transfer_data_uses_default_when_no_app(self):
        outer, payload = _render_threshold_payload(_SENTINEL, blob_size=5000)
        assert outer.get("__webcompy_compressed__") is True
        assert payload["__webcompy_transfer_version__"] == 3
        assert payload["signals"]
