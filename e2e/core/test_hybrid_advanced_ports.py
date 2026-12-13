from __future__ import annotations

import pathlib
import re
import urllib.request

import pytest
from playwright.sync_api import Route, expect

from e2e.core.conftest import _wait_for_pyscript_init

pytestmark = pytest.mark.e2e


def test_theme_i18n_and_prepaint_hydrate_cleanly(
    page, page_on, server_url, console_messages, serving_mode: str
) -> None:
    page = page_on("/hybrid-advanced")
    expect(page.locator("[data-testid='hybrid-advanced-page']")).to_be_visible()
    expect(page.locator("[data-testid='adv-theme-val']")).to_have_text("system")
    expect(page.locator("[data-testid='adv-i18n-locale']")).to_have_text("en")
    expect(page.locator("[data-testid='adv-i18n-text']")).to_have_text("Hello Hybrid")
    expect(page.locator("[data-testid='adv-accent-val']")).to_have_text("ocean")
    expect(page.locator("[data-testid='adv-density-val']")).to_have_text("compact")
    assert [m for m in console_messages if "Hydration mismatches detected" in m.text] == []

    page.locator("[data-testid='adv-theme-dark']").click()
    page.locator("[data-testid='adv-accent-amber']").click()
    page.locator("[data-testid='adv-density-spacious']").click()
    if serving_mode == "prod":
        page.locator("[data-testid='adv-i18n-ja']").click()
        expect(page.locator("[data-testid='adv-i18n-locale']")).to_have_text("ja")
        expect(page.locator("[data-testid='adv-i18n-text']")).to_have_text("こんにちはハイブリッド")

    expect(page.locator("[data-testid='adv-theme-val']")).to_have_text("dark")
    expect(page.locator("[data-testid='adv-accent-val']")).to_have_text("amber")
    expect(page.locator("[data-testid='adv-density-val']")).to_have_text("spacious")

    try:
        page.goto(f"{server_url}hybrid-advanced")
        _wait_for_pyscript_init(page, console_messages)

        expect(page.locator("[data-testid='adv-theme-val']")).to_have_text("dark")
        expect(page.locator("[data-testid='adv-accent-val']")).to_have_text("amber")
        expect(page.locator("[data-testid='adv-density-val']")).to_have_text("spacious")
        if serving_mode == "prod":
            expect(page.locator("[data-testid='adv-i18n-locale']")).to_have_text("ja")
            expect(page.locator("[data-testid='adv-i18n-text']")).to_have_text("こんにちはハイブリッド")
        else:
            expect(page.locator("[data-testid='adv-i18n-locale']")).to_have_text("en")
            expect(page.locator("[data-testid='adv-i18n-text']")).to_have_text("Hello Hybrid")
        assert [m for m in console_messages if "Hydration mismatches detected" in m.text] == []

        if serving_mode != "prod":
            page.locator("[data-testid='adv-i18n-ja']").click()
            expect(page.locator("[data-testid='adv-i18n-locale']")).to_have_text("ja")
            expect(page.locator("[data-testid='adv-i18n-text']")).to_have_text("こんにちはハイブリッド")

            page.goto(f"{server_url}hybrid-advanced")
            _wait_for_pyscript_init(page, console_messages)
            expect(page.locator("[data-testid='adv-i18n-locale']")).to_have_text("ja")
            expect(page.locator("[data-testid='adv-i18n-text']")).to_have_text("こんにちはハイブリッド")
    finally:
        page.evaluate(
            "() => {"
            "  window.localStorage.removeItem('e2e-accent');"
            "  document.cookie = 'webcompy-theme=; Max-Age=0; path=/';"
            "  document.cookie = 'webcompy-locale=; Max-Age=0; path=/';"
            "  document.cookie = 'e2e-cookie-density=; Max-Age=0; path=/';"
            "}"
        )


def test_scroll_restoration_async_route_swap(page_on) -> None:
    page = page_on("/scroll-long")
    expect(page.locator("[data-testid='scroll-long-page']")).to_be_visible()

    target_link = page.locator("[data-testid='scroll-nav-async-target']")
    target_link.scroll_into_view_if_needed()
    page.wait_for_function("window.scrollY > 0")
    saved_y = page.evaluate("window.scrollY")

    target_link.click()
    expect(page.locator("[data-testid='scroll-async-ready']")).to_have_text("async-loaded")
    page.wait_for_function("window.scrollY === 0")

    page.go_back()
    expect(page.locator("[data-testid='scroll-long-page']")).to_be_visible()
    page.wait_for_function(f"Math.abs(window.scrollY - {saved_y}) < 50")


def test_transition_reduced_motion(page, server_url, console_messages) -> None:
    page.emulate_media(reduced_motion="reduce")
    page.goto(f"{server_url}transition")
    _wait_for_pyscript_init(page, console_messages)

    page.locator("[data-testid='toggle-fade']").click()
    box = page.locator("[data-testid='fade-box']")
    expect(box).to_be_visible()
    expect(box).not_to_contain_class("fade-enter-active", timeout=400)

    page.locator("[data-testid='toggle-fade']").click()
    expect(box).to_have_count(0, timeout=400)


def test_custom_element_under_strict_csp(page, server_url, console_messages, runtime_mode: str) -> None:
    if runtime_mode == "micropython-worker":
        with urllib.request.urlopen(f"{server_url}hybrid-advanced", timeout=15) as resp:
            raw_html = resp.read().decode("utf-8")
        gate_match = re.search(
            r"<script\b[^>]*>((?:(?!</script>).)*?window\.__wcp_js_gate=.*?)</script>",
            raw_html,
            re.DOTALL,
        )
        assert gate_match is not None, "Expected inline __wcp_js_gate script in micropython-worker HTML"
        gate_script = gate_match.group(1)

        probe_errors: list[str] = []

        def _on_probe_error(err: object) -> None:
            probe_errors.append(str(err))

        page.on("pageerror", _on_probe_error)
        probe_csp = "script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'"
        probe_runner = (
            "window.__cspProbePromise = (async () => {"
            "  const events = [];"
            "  const el = document.querySelector('csp-probe-badge');"
            "  el.__wcp_bid__ = 7;"
            "  el.__wcp_cb__ = (bid, evType, name, newVal) => events.push([bid, evType, name || null, newVal || null]);"
            "  const defined = window.__wcp_js_gate.defineCustomElement('csp-probe-badge', ['tone']);"
            "  el.setAttribute('tone', 'emerald');"
            "  el.remove();"
            "  let evalErr = null;"
            "  try { eval('1+1'); } catch (e) { evalErr = e.name; }"
            "  let fnErr = null;"
            "  try { new Function('return 1')(); } catch (e) { fnErr = e.name; }"
            "  return { evalErr, fnErr, defined, events };"
            "})();"
        )
        probe_html = (
            "<!DOCTYPE html><html><head><title>Strict CSP Probe</title></head>"
            f"<body><script>{gate_script}</script>"
            f"<csp-probe-badge tone='init'></csp-probe-badge><script>{probe_runner}</script></body></html>"
        )

        def _serve_csp_probe(route: Route) -> None:
            route.fulfill(
                status=200,
                headers={"content-type": "text/html; charset=utf-8", "content-security-policy": probe_csp},
                body=probe_html,
            )

        page.route("**/__strict_csp_probe__", _serve_csp_probe)
        try:
            page.goto(f"{server_url}__strict_csp_probe__")
            probe_result = page.evaluate("() => window.__cspProbePromise")
            assert probe_result["evalErr"] == "EvalError"
            assert probe_result["fnErr"] == "EvalError"
            assert probe_result["defined"] == [True, True, "", ""]
            assert [7, 1, None, None] in probe_result["events"]
            assert [7, 3, "tone", "emerald"] in probe_result["events"]
            assert [7, 2, None, None] in probe_result["events"]
            assert probe_errors == []
        finally:
            console_messages.clear()
            page.remove_listener("pageerror", _on_probe_error)
            page.unroute("**/__strict_csp_probe__")

        page.add_init_script(
            "(() => {"
            "  window.__wcpDefineCeCount = 0;"
            "  window.__wcpEvalCallsInDefineCe = 0;"
            "  window.__wcpFnCallsInDefineCe = 0;"
            "  let inDefineCe = false;"
            "  const origEval = window.eval;"
            "  window.eval = function(...args) {"
            "    if (inDefineCe) window.__wcpEvalCallsInDefineCe += 1;"
            "    return origEval.apply(this, args);"
            "  };"
            "  window.Function = new Proxy(window.Function, {"
            "    apply(target, thisArg, args) {"
            "      if (inDefineCe) window.__wcpFnCallsInDefineCe += 1;"
            "      return Reflect.apply(target, thisArg, args);"
            "    },"
            "    construct(target, args, newTarget) {"
            "      if (inDefineCe) window.__wcpFnCallsInDefineCe += 1;"
            "      return Reflect.construct(target, args, newTarget);"
            "    }"
            "  });"
            "  let gateVal;"
            "  Object.defineProperty(window, '__wcp_js_gate', {"
            "    configurable: true,"
            "    get() { return gateVal; },"
            "    set(v) {"
            "      if (v && typeof v.defineCustomElement === 'function') {"
            "        const origDef = v.defineCustomElement.bind(v);"
            "        v.defineCustomElement = function(...args) {"
            "          window.__wcpDefineCeCount += 1;"
            "          inDefineCe = true;"
            "          try { return origDef(...args); } finally { inDefineCe = false; }"
            "        };"
            "      }"
            "      gateVal = v;"
            "    }"
            "  });"
            "})();"
        )

    page.goto(f"{server_url}hybrid-advanced")
    _wait_for_pyscript_init(page, console_messages)

    expect(page.locator("[data-testid='adv-ce-mounted']")).to_have_text("1")
    expect(page.locator("[data-testid='adv-ce-unmounted']")).to_have_text("0")

    badge = page.locator("adv-badge")
    expect(badge).to_have_count(1)
    badge.evaluate("el => el.setAttribute('tone', 'emerald')")
    expect(page.locator("[data-testid='adv-badge-tone']")).to_have_text("emerald")

    page.locator("[data-testid='adv-ce-toggle']").click()
    expect(page.locator("adv-badge")).to_have_count(0)
    expect(page.locator("[data-testid='adv-ce-unmounted']")).to_have_text("1")

    if runtime_mode == "micropython-worker":
        metrics = page.evaluate(
            "() => ({"
            "  defCount: window.__wcpDefineCeCount,"
            "  evalCalls: window.__wcpEvalCallsInDefineCe,"
            "  fnCalls: window.__wcpFnCallsInDefineCe"
            "})"
        )
        assert metrics["defCount"] >= 1
        assert metrics["evalCalls"] == 0
        assert metrics["fnCalls"] == 0
    assert not any("EvalError" in m.text or "unsafe-eval" in m.text for m in console_messages)


def test_codeblock_clipboard_and_bounding_client_rect(page, context, page_on) -> None:
    context.grant_permissions(["clipboard-read", "clipboard-write"])
    page = page_on("/hybrid-advanced")

    copy_btn = page.locator("[data-testid='adv-codeblock-box'] .code-block-copy")
    copy_btn.click()
    expect(copy_btn).to_have_attribute("data-copied", "true")
    expect(copy_btn).to_have_text("Copied")
    assert page.evaluate("navigator.clipboard.readText()") == "print('hybrid-copy')"

    page.locator("[data-testid='adv-measure-btn']").click()
    expect(page.locator("[data-testid='adv-rect-val']")).to_have_text("180x64")


def test_file_input_and_transferable_download(page_on) -> None:
    page = page_on("/hybrid-advanced")

    page.locator("[data-testid='adv-file-input']").set_input_files(
        {
            "name": "sample-upload.bin",
            "mimeType": "application/octet-stream",
            "buffer": b"abcdef123456",
        }
    )
    expect(page.locator("[data-testid='adv-file-val']")).to_have_text("sample-upload.bin:12")

    with page.expect_download() as dl_info:
        page.locator("[data-testid='adv-download-btn']").click()
    download = dl_info.value
    assert download.suggested_filename == "hybrid-report.txt"
    downloaded_path = pathlib.Path(download.path())
    assert downloaded_path.read_bytes() == b"hybrid-download-payload"
