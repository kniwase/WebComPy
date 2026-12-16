"""E2E tests for FileInput and FileDropzone across pyodide and micropython-worker."""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e


def _wait_page(page_on):
    page = page_on("/ui-file-controls")
    expect(page.locator("[data-testid='ui-file-controls-page']")).to_be_visible()
    return page


def test_file_input_select_clear_and_reselect_same_file(page_on) -> None:
    page = _wait_page(page_on)
    field_el = page.locator(".ufc-file-input-field")
    file_input = field_el.locator("input[type='file']")
    root = field_el.locator(".webcompy-file-input")

    expect(root).to_have_attribute("data-state", "valid")
    payload = {"name": "report.csv", "mimeType": "text/csv", "buffer": b"a,b\n1,2\n"}
    file_input.set_input_files(payload)

    expect(root).to_have_attribute("data-has-files", "true")
    expect(field_el.locator(".webcompy-file-input-files")).to_have_text("report.csv")
    assert file_input.input_value() == ""

    clear_btn = field_el.locator(".webcompy-file-input-clear")
    expect(clear_btn).to_be_visible()
    clear_btn.click()

    expect(field_el.locator(".webcompy-file-input-files")).to_have_text("No file selected")
    assert file_input.input_value() == ""

    file_input.set_input_files(payload)
    expect(root).to_have_attribute("data-has-files", "true")
    expect(field_el.locator(".webcompy-file-input-files")).to_have_text("report.csv")


def test_file_dropzone_drag_drop_accept_rejection_and_no_navigation(page_on) -> None:
    page = _wait_page(page_on)
    initial_url = page.url
    drop_field = page.locator(".ufc-file-dropzone-field")
    root = drop_field.locator(".webcompy-file-dropzone")

    page.evaluate(
        """() => {
            const surface = document.querySelector('.ufc-file-dropzone-field .webcompy-file-dropzone-surface');
            const dt = new DataTransfer();
            dt.items.add(new File(['col\\n1\\n'], 'dataset.csv', { type: 'text/csv' }));
            dt.items.add(new File(['pngdata'], 'photo.png', { type: 'image/png' }));
            surface.dispatchEvent(new DragEvent('dragenter', { bubbles: true, cancelable: true, dataTransfer: dt }));
            surface.dispatchEvent(new DragEvent('dragover', { bubbles: true, cancelable: true, dataTransfer: dt }));
            surface.dispatchEvent(new DragEvent('drop', { bubbles: true, cancelable: true, dataTransfer: dt }));
        }"""
    )

    assert page.url == initial_url
    expect(root).to_have_attribute("data-has-files", "true")
    expect(drop_field.locator(".webcompy-file-dropzone-files")).to_have_text("dataset.csv")
    expect(page.locator("[data-testid='ufc-file-rejected']")).to_have_text("photo.png")


def test_form_validation_submit_reset_and_theme_contrast(page_on) -> None:
    page = _wait_page(page_on)
    page.locator("[data-testid='ufc-file-submit']").click()

    input_root = page.locator(".ufc-file-input-field .webcompy-file-input")
    drop_root = page.locator(".ufc-file-dropzone-field .webcompy-file-dropzone")
    expect(input_root).to_have_attribute("data-state", "invalid")
    expect(drop_root).to_have_attribute("data-state", "invalid")

    page.locator(".ufc-file-input-field input[type='file']").set_input_files(
        {"name": "one.csv", "mimeType": "text/csv", "buffer": b"x\n1\n"}
    )
    page.locator(".ufc-file-dropzone-field input[type='file']").set_input_files(
        {"name": "two.csv", "mimeType": "text/csv", "buffer": b"y\n2\n"}
    )
    expect(input_root).to_have_attribute("data-state", "valid")
    expect(drop_root).to_have_attribute("data-state", "valid")

    page.locator("[data-testid='ufc-file-submit']").click()
    expect(page.locator("[data-testid='ufc-file-status']")).to_have_text("submitted:one.csv|two.csv")

    light_bg = page.evaluate(
        "getComputedStyle(document.querySelector('.ufc-file-dropzone-field .webcompy-file-dropzone-surface')).backgroundColor"
    )
    light_fg = page.evaluate(
        "getComputedStyle(document.querySelector('.ufc-file-dropzone-field .webcompy-file-dropzone-surface')).color"
    )
    assert light_bg != light_fg

    page.locator("[data-testid='ufc-theme-toggle']").click()
    expect(page.locator("[data-testid='ufc-theme-toggle']")).to_have_text("Theme: dark")
    page.wait_for_function(
        f"getComputedStyle(document.querySelector('.ufc-file-dropzone-field .webcompy-file-dropzone-surface')).backgroundColor !== {light_bg!r}"
    )
    dark_bg = page.evaluate(
        "getComputedStyle(document.querySelector('.ufc-file-dropzone-field .webcompy-file-dropzone-surface')).backgroundColor"
    )
    dark_fg = page.evaluate(
        "getComputedStyle(document.querySelector('.ufc-file-dropzone-field .webcompy-file-dropzone-surface')).color"
    )
    assert dark_bg != dark_fg
    assert dark_bg != light_bg

    page.locator("[data-testid='ufc-file-reset']").click()
    expect(page.locator("[data-testid='ufc-file-status']")).to_have_text("idle")
    expect(page.locator(".ufc-file-input-field .webcompy-file-input-files")).to_have_text("No file selected")
