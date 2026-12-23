import pytest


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
