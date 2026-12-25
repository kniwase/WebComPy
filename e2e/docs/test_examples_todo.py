import pytest
from playwright.sync_api import expect

from e2e.docs.conftest import _wait_for_demo_iframe, _wait_for_pyscript_init


@pytest.mark.e2e
def test_examples_todo_initial_items(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/examples/todo")
    assert page.title() == "ToDo List - WebComPy Docs"
    expect(page.locator("article.prose h1")).to_have_text("ToDo List")
    expect(page.get_by_role("heading", name="Next steps")).to_be_visible()

    frame = _wait_for_demo_iframe(page, "todo")
    assert frame.locator("span").filter(has_text="Try WebComPy").first.is_visible()
    assert frame.locator("span").filter(has_text="Create WebComPy project").first.is_visible()


@pytest.mark.e2e
def test_examples_todo_add_item(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/examples/todo")
    frame = _wait_for_demo_iframe(page, "todo")
    input_field = frame.locator("p").locator("input").first
    input_field.fill("Test item")
    frame.get_by_role("button", name="Add ToDo").click()
    expect(frame.locator("li").filter(has_text="Test item")).to_be_visible()


@pytest.mark.e2e
def test_examples_todo_remove_done_items(docs_page_on, page, assert_no_console_errors):
    page_errors: list[object] = []
    page.on("pageerror", lambda err: page_errors.append(err))
    page = docs_page_on("/documents/examples/todo")
    frame = _wait_for_demo_iframe(page, "todo")
    checkboxes = frame.locator("input[type='checkbox']")
    checkboxes.first.check()
    frame.get_by_role("button", name="Remove Done Items").click()
    expect(frame.locator("li").filter(has_text="Try WebComPy")).not_to_be_visible()
    assert page_errors == []


@pytest.mark.e2e
def test_examples_todo_filter_and_empty_state(docs_page_on, assert_no_console_errors):
    page = docs_page_on("/documents/examples/todo")
    frame = _wait_for_demo_iframe(page, "todo")
    frame.get_by_role("button", name="Done", exact=True).click()
    expect(frame.locator("li")).to_have_count(0)
    expect(frame.get_by_text("No matching tasks.")).to_be_visible()

    frame.get_by_role("button", name="All", exact=True).click()
    frame.locator("input[type='checkbox']").first.check()
    frame.get_by_role("button", name="Done", exact=True).click()
    expect(frame.locator("li")).to_have_count(1)
    expect(frame.locator("li").filter(has_text="Try WebComPy")).to_be_visible()
    expect(frame.get_by_text("No matching tasks.")).to_have_count(0)

    frame.get_by_role("button", name="Active", exact=True).click()
    expect(frame.locator("li")).to_have_count(1)
    expect(frame.locator("li").filter(has_text="Create WebComPy project")).to_be_visible()


@pytest.mark.e2e
def test_examples_todo_reload_no_error(docs_page_on, docs_console_messages, assert_no_console_errors):
    page = docs_page_on("/documents/examples/todo")
    page.reload()
    _wait_for_pyscript_init(page, docs_console_messages)
