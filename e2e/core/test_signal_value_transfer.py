from __future__ import annotations

import pytest

pytestmark = pytest.mark.e2e


class TestSignalHydrationNoRegression:
    """Verify the existing Signal-based pages still hydrate cleanly.

    The /reactive page uses local-variable Signals. Adding the signals
    transfer pipeline must not break its hydration: the transferred
    empty/passthrough signals section should not interfere with the
    local signals, the loading indicator should disappear, and the
    page should be interactive without console errors.
    """

    def test_reactive_page_hydrates_with_intact_local_signals(self, page_on, assert_no_console_errors):
        page = page_on("/reactive")
        page.wait_for_selector("#webcompy-loading", state="hidden", timeout=30000)
        page.wait_for_selector("#webcompy-app:not([hidden])", timeout=30000)
        page.wait_for_selector("[data-testid='reactive-page']", timeout=30000)

        from playwright.sync_api import expect

        expect(page.locator("[data-testid='count']")).to_have_text("0")
        expect(page.locator("[data-testid='doubled']")).to_have_text("0")

        page.locator("[data-testid='increment-btn']").click()
        expect(page.locator("[data-testid='count']")).to_have_text("1")
        expect(page.locator("[data-testid='doubled']")).to_have_text("2")

        page.locator("[data-testid='list-add-btn']").click()
        expect(page.locator("[data-testid='list-count']")).to_have_text("4")
