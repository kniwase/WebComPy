from __future__ import annotations

import re
from pathlib import Path

from docs_app.docs_manifest import DOCS_INDEX, DOCS_ROOT, flatten_pages

DOCS_DIR = Path(__file__).parent.parent / "docs_app" / "documents"
_LINK_TARGET_RE = re.compile(r"\]\(([^)\s]+)")


def _body_link_targets() -> list[tuple[str, int, str]]:
    md_files = sorted(DOCS_DIR.glob("*.md"))
    assert md_files, f"No docs Markdown bodies found under {DOCS_DIR}"
    targets: list[tuple[str, int, str]] = []
    for md_file in md_files:
        for lineno, line in enumerate(md_file.read_text(encoding="utf-8").splitlines(), start=1):
            for match in _LINK_TARGET_RE.finditer(line):
                targets.append((md_file.name, lineno, match.group(1)))
    return targets


def test_docs_bodies_do_not_link_to_md_sources() -> None:
    failures = [f"{name}:{lineno}: {target}" for name, lineno, target in _body_link_targets() if target.endswith(".md")]
    assert not failures, "docs bodies must link to rendered-site URLs:\n" + "\n".join(failures)


def test_docs_body_links_resolve_to_manifest_paths() -> None:
    valid_paths = {DOCS_INDEX["path"], *(page["path"] for page in flatten_pages())}
    failures: list[str] = []
    for name, lineno, target in _body_link_targets():
        if target.startswith("#"):
            failures.append(f"{name}:{lineno}: {target} (bare fragment breaks under <base href='/'>)")
            continue
        path = target.split("#", 1)[0]
        if path != DOCS_ROOT and not path.startswith(DOCS_ROOT + "/"):
            continue
        if path.rstrip("/") not in valid_paths:
            failures.append(f"{name}:{lineno}: {target}")
    assert not failures, "docs body links must resolve to manifest page paths:\n" + "\n".join(failures)


def test_basic_and_advanced_split_policy_pairs_are_reciprocal() -> None:
    pairs = [
        (
            "basic_routing.md",
            "/documents/basic/routing",
            "routing_deep_dive.md",
            "/documents/advanced/routing-deep-dive",
        ),
        (
            "basic_forms.md",
            "/documents/basic/forms",
            "ui_headless_contract.md",
            "/documents/advanced/ui-headless-contract",
        ),
        (
            "basic_storage.md",
            "/documents/basic/storage",
            "persistence_patterns.md",
            "/documents/advanced/persistence-patterns",
        ),
        (
            "basic_components.md",
            "/documents/basic/components",
            "custom_elements.md",
            "/documents/advanced/custom-elements",
        ),
        (
            "basic_http_async.md",
            "/documents/basic/http-and-async",
            "typed_api_deep_dive.md",
            "/documents/advanced/typed-api-deep-dive",
        ),
        (
            "ui_primitives.md",
            "/documents/basic/ui-primitives",
            "ui_headless_contract.md",
            "/documents/advanced/ui-headless-contract",
        ),
        (
            "overlay.md",
            "/documents/basic/overlay",
            "ui_headless_contract.md",
            "/documents/advanced/ui-headless-contract",
        ),
        (
            "disclosure.md",
            "/documents/basic/disclosure",
            "ui_headless_contract.md",
            "/documents/advanced/ui-headless-contract",
        ),
        (
            "basic_http_async.md",
            "/documents/basic/http-and-async",
            "middleware.md",
            "/documents/advanced/middleware",
        ),
        (
            "ssr_ssg.md",
            "/documents/advanced/ssr-and-ssg",
            "server_cli_reference.md",
            "/documents/server/cli-reference",
        ),
        (
            "hydration_and_transfer.md",
            "/documents/advanced/hydration-and-transfer",
            "server_serving_modes.md",
            "/documents/server/serving-modes",
        ),
        (
            "basic_components.md",
            "/documents/basic/components",
            "example_hello_world.md",
            "/documents/examples/hello-world",
        ),
        (
            "basic_reactive_state.md",
            "/documents/basic/reactive-state",
            "example_todo.md",
            "/documents/examples/todo",
        ),
        (
            "basic_forms.md",
            "/documents/basic/forms",
            "example_forms.md",
            "/documents/examples/forms",
        ),
        (
            "basic_routing.md",
            "/documents/basic/routing",
            "example_routing.md",
            "/documents/examples/routing",
        ),
        (
            "routing_deep_dive.md",
            "/documents/advanced/routing-deep-dive",
            "example_routing.md",
            "/documents/examples/routing",
        ),
        (
            "basic_storage.md",
            "/documents/basic/storage",
            "example_storage_sync.md",
            "/documents/examples/storage-sync",
        ),
        (
            "persistence_patterns.md",
            "/documents/advanced/persistence-patterns",
            "example_storage_sync.md",
            "/documents/examples/storage-sync",
        ),
        (
            "transition.md",
            "/documents/advanced/transition",
            "example_transition.md",
            "/documents/examples/transition",
        ),
        (
            "teleport.md",
            "/documents/advanced/teleport",
            "example_teleport.md",
            "/documents/examples/teleport",
        ),
        (
            "i18n.md",
            "/documents/advanced/i18n",
            "example_i18n_playground.md",
            "/documents/examples/i18n-playground",
        ),
        (
            "server_serving_modes.md",
            "/documents/server/serving-modes",
            "example_matplotlib.md",
            "/documents/examples/matplotlib",
        ),
        (
            "basic_http_async.md",
            "/documents/basic/http-and-async",
            "example_http_fetch.md",
            "/documents/examples/http-fetch",
        ),
        (
            "typed_api_deep_dive.md",
            "/documents/advanced/typed-api-deep-dive",
            "example_http_fetch.md",
            "/documents/examples/http-fetch",
        ),
        (
            "middleware.md",
            "/documents/advanced/middleware",
            "example_fetch_middleware.md",
            "/documents/examples/fetch-middleware",
        ),
        (
            "middleware.md",
            "/documents/advanced/middleware",
            "example_rpc_middleware.md",
            "/documents/examples/rpc-middleware",
        ),
        (
            "rpc_contracts.md",
            "/documents/advanced/rpc-contracts",
            "example_rpc_middleware.md",
            "/documents/examples/rpc-middleware",
        ),
        (
            "rpc.md",
            "/documents/advanced/rpc",
            "example_rpc_middleware.md",
            "/documents/examples/rpc-middleware",
        ),
        (
            "basic_components.md",
            "/documents/basic/components",
            "api_core_app_components.md",
            "/documents/api/app-and-components",
        ),
        (
            "basic_template_html.md",
            "/documents/basic/template-html",
            "api_core_template_markdown.md",
            "/documents/api/template-and-markdown",
        ),
        (
            "basic_reactive_state.md",
            "/documents/basic/reactive-state",
            "api_core_reactivity.md",
            "/documents/api/reactivity",
        ),
        (
            "basic_routing.md",
            "/documents/basic/routing",
            "api_core_elements_routing.md",
            "/documents/api/elements-and-routing",
        ),
        (
            "basic_forms.md",
            "/documents/basic/forms",
            "api_core_data.md",
            "/documents/api/data",
        ),
        (
            "ui_primitives.md",
            "/documents/basic/ui-primitives",
            "api_ui.md",
            "/documents/api/ui",
        ),
        (
            "server_cli_reference.md",
            "/documents/server/cli-reference",
            "api_server_cli.md",
            "/documents/api/server-and-cli",
        ),
        (
            "server_testing.md",
            "/documents/server/testing",
            "api_testing.md",
            "/documents/api/testing",
        ),
        (
            "migration_from_jinja2_fastapi.md",
            "/documents/migration/from-jinja2-fastapi",
            "migration_compatibility_notes.md",
            "/documents/migration/compatibility-notes",
        ),
        (
            "server_asgi_integration.md",
            "/documents/server/asgi-integration",
            "migration_from_jinja2_fastapi.md",
            "/documents/migration/from-jinja2-fastapi",
        ),
        (
            "basic_template_html.md",
            "/documents/basic/template-html",
            "migration_compatibility_notes.md",
            "/documents/migration/compatibility-notes",
        ),
        (
            "rpc_contracts.md",
            "/documents/advanced/rpc-contracts",
            "web_workers.md",
            "/documents/advanced/web-workers",
        ),
        (
            "pwa.md",
            "/documents/advanced/pwa",
            "web_workers.md",
            "/documents/advanced/web-workers",
        ),
        (
            "server_testing.md",
            "/documents/server/testing",
            "web_workers.md",
            "/documents/advanced/web-workers",
        ),
        (
            "server_serving_modes.md",
            "/documents/server/serving-modes",
            "web_workers.md",
            "/documents/advanced/web-workers",
        ),
        (
            "web_workers.md",
            "/documents/advanced/web-workers",
            "example_web_workers.md",
            "/documents/examples/web-workers",
        ),
        (
            "web_workers.md",
            "/documents/advanced/web-workers",
            "example_worker_matplotlib.md",
            "/documents/examples/worker-matplotlib",
        ),
        (
            "example_web_workers.md",
            "/documents/examples/web-workers",
            "example_worker_matplotlib.md",
            "/documents/examples/worker-matplotlib",
        ),
        (
            "example_matplotlib.md",
            "/documents/examples/matplotlib",
            "example_worker_matplotlib.md",
            "/documents/examples/worker-matplotlib",
        ),
        (
            "server_project_configuration.md",
            "/documents/server/project-configuration",
            "web_workers.md",
            "/documents/advanced/web-workers",
        ),
        (
            "web_workers.md",
            "/documents/advanced/web-workers",
            "hybrid_runtime.md",
            "/documents/advanced/hybrid-runtime",
        ),
        (
            "loading_screen.md",
            "/documents/advanced/loading-screen",
            "hybrid_runtime.md",
            "/documents/advanced/hybrid-runtime",
        ),
        (
            "hydration_and_transfer.md",
            "/documents/advanced/hydration-and-transfer",
            "hybrid_runtime.md",
            "/documents/advanced/hybrid-runtime",
        ),
        (
            "server_project_configuration.md",
            "/documents/server/project-configuration",
            "hybrid_runtime.md",
            "/documents/advanced/hybrid-runtime",
        ),
        (
            "server_serving_modes.md",
            "/documents/server/serving-modes",
            "hybrid_runtime.md",
            "/documents/advanced/hybrid-runtime",
        ),
        (
            "server_testing.md",
            "/documents/server/testing",
            "hybrid_runtime.md",
            "/documents/advanced/hybrid-runtime",
        ),
        (
            "hybrid_runtime.md",
            "/documents/advanced/hybrid-runtime",
            "example_hybrid_runtime.md",
            "/documents/examples/hybrid-runtime",
        ),
        (
            "example_web_workers.md",
            "/documents/examples/web-workers",
            "example_hybrid_runtime.md",
            "/documents/examples/hybrid-runtime",
        ),
        (
            "example_worker_matplotlib.md",
            "/documents/examples/worker-matplotlib",
            "example_hybrid_runtime.md",
            "/documents/examples/hybrid-runtime",
        ),
        (
            "rpc_contracts.md",
            "/documents/advanced/rpc-contracts",
            "data_contracts_and_cache.md",
            "/documents/advanced/data-contracts-and-cache",
        ),
        (
            "web_workers.md",
            "/documents/advanced/web-workers",
            "local_sqlite_and_sync.md",
            "/documents/advanced/local-sqlite-and-sync",
        ),
        (
            "persistence_patterns.md",
            "/documents/advanced/persistence-patterns",
            "data_contracts_and_cache.md",
            "/documents/advanced/data-contracts-and-cache",
        ),
        (
            "persistence_patterns.md",
            "/documents/advanced/persistence-patterns",
            "local_sqlite_and_sync.md",
            "/documents/advanced/local-sqlite-and-sync",
        ),
        (
            "data_contracts_and_cache.md",
            "/documents/advanced/data-contracts-and-cache",
            "local_sqlite_and_sync.md",
            "/documents/advanced/local-sqlite-and-sync",
        ),
        (
            "data_contracts_and_cache.md",
            "/documents/advanced/data-contracts-and-cache",
            "server_database_connections.md",
            "/documents/server/database-connections",
        ),
        (
            "local_sqlite_and_sync.md",
            "/documents/advanced/local-sqlite-and-sync",
            "server_database_connections.md",
            "/documents/server/database-connections",
        ),
        (
            "server_database_connections.md",
            "/documents/server/database-connections",
            "server_deployment_templates.md",
            "/documents/server/deployment-templates",
        ),
        (
            "server_asgi_integration.md",
            "/documents/server/asgi-integration",
            "server_database_connections.md",
            "/documents/server/database-connections",
        ),
        (
            "server_asgi_integration.md",
            "/documents/server/asgi-integration",
            "server_deployment_templates.md",
            "/documents/server/deployment-templates",
        ),
        (
            "server_testing.md",
            "/documents/server/testing",
            "local_sqlite_and_sync.md",
            "/documents/advanced/local-sqlite-and-sync",
        ),
        (
            "local_sqlite_and_sync.md",
            "/documents/advanced/local-sqlite-and-sync",
            "example_local_sqlite_analytics.md",
            "/documents/examples/local-sqlite-analytics",
        ),
        (
            "data_contracts_and_cache.md",
            "/documents/advanced/data-contracts-and-cache",
            "example_local_sqlite_analytics.md",
            "/documents/examples/local-sqlite-analytics",
        ),
        (
            "server_deployment_templates.md",
            "/documents/server/deployment-templates",
            "example_local_sqlite_analytics.md",
            "/documents/examples/local-sqlite-analytics",
        ),
    ]
    by_file: dict[str, set[str]] = {}
    for name, _lineno, target in _body_link_targets():
        by_file.setdefault(name, set()).add(target.split("#", 1)[0].rstrip("/"))

    for basic_file, basic_path, adv_file, adv_path in pairs:
        assert adv_path in by_file.get(basic_file, set()), f"{basic_file} missing link to {adv_path}"
        assert basic_path in by_file.get(adv_file, set()), f"{adv_file} missing back-link to {basic_path}"
