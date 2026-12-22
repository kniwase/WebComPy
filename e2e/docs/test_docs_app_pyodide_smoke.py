import re

import pytest
from playwright.sync_api import expect

from e2e.docs.conftest import _wait_for_demo_iframe

pytestmark = pytest.mark.e2e


def test_docs_app_pyodide_default_smoke(docs_app_page, docs_page_on, assert_no_console_errors):
    page = docs_app_page
    expect(page.locator("script#wc-manifest")).to_have_count(1)
    expect(page.locator('script[type="module"][src*="/_webcompy-runtime/main."]')).to_have_count(1)
    expect(page.locator('script[type="py"]')).to_have_count(0)
    expect(page.locator('script[type="mpy"][config]')).to_have_count(0)

    get_started = page.get_by_role("link", name="Get Started")
    expect(get_started).to_be_visible()
    get_started.click()
    expect(page).to_have_url(re.compile(r"/documents/getting-started/what-is-webcompy/?$"))
    expect(page.locator(".docs-sidebar")).to_be_visible()

    docs_page_on("/documents/examples/hello-world")
    frame = _wait_for_demo_iframe(page, "helloworld")
    expect(frame.get_by_role("heading", name="Hello WebComPy!")).to_be_visible()
