---
title: Flow Step 4 — Custom Components & Deploy
description: Mount a declarative @define_component() RunHealthBadge with ui.mount() and reactive theme-token styling, route the Flow app with double-decorator @router.page(...) outside @define_flow_component(display="block"), and build a static offline site with webcompy generate.
---

# Flow Step 4 — Custom Components & Deploy

In this final step (~10 minutes), you finish the Experiment Metrics Dashboard by mounting a declarative health badge inside the Flow builder, routing the Flow component with double decorators, and generating a static site bundle. The dashboard ships with offline synthetic data and zero CDN dependencies, so the generated `dist/` output runs anywhere static files are served.

The live interactive demo and complete source for this step appear at the bottom of the page.

## Mounting a declarative component with `ui.mount(...)`

Define `RunHealthBadge` as an ordinary declarative `@define_component()` returning a `span` styled with reactive theme tokens (`var(--color-...)`) — its border `Computed` switches between the success and warning colors as the `healthy` prop changes:

```python
from typing import Any

from webcompy.components import ComponentContext, define_component
from webcompy.elements import span
from webcompy.signal import use_computed


@define_component()
def RunHealthBadge(context: ComponentContext[dict[str, Any]]) -> Any:
    healthy = context.props["healthy"]
    return span(
        cls={"run-health-badge": True, "is-healthy": healthy},
        style={
            "display": "inline-block",
            "padding": "0.125rem 0.625rem",
            "border-radius": "999px",
            "background": "var(--color-bg-elevated)",
            "color": "var(--color-fg)",
            "border": use_computed(
                lambda: "1px solid var(--color-success)" if healthy.value else "1px solid var(--color-warning)"
            ),
            "box-shadow": "inset 0 0 0 1px var(--color-border)",
        },
    )[context.props["label"]]
```

Mount it inside the Flow builder with `ui.mount(...)`, passing the hoisted `is_healthy` and `health_label` computeds as props so the badge updates whenever the filtered metrics change:

```python
ui.heading("Experiment Metrics Dashboard", level=1)
ui.mount(RunHealthBadge(label=health_label, healthy=is_healthy))
ui.text("Stage filter and run edits, then apply them to update every metric, table, and chart.")
```

## Routing with double decorators

To serve the Flow app at a route, stack `@router.page("/dashboard")` **outside** `@define_flow_component(display="block")`: the outer decorator registers the route, and the inner one owns host options such as `display` and `cls`:

```python
from webcompy.flow import FlowUI, define_flow_component
from webcompy.router import Router

router = Router()


@router.page("/dashboard")
@define_flow_component(display="block")
def ExperimentStep4App(ui: FlowUI) -> None:
    ui.heading("Experiment Metrics Dashboard", level=1)
```

The demo on this page runs `ExperimentStep4App` as the root component of `WebComPyApp` instead of registering a route, so the badge and controls above work identically in both arrangements.

## Building and deploying the static site

Generate the static bundle from the project root with `webcompy generate`:

```bash
uv run python -m webcompy generate
```

WebComPy pre-renders every configured route to HTML inside `dist/`, bundles the application package, copies `static/` assets, and prepares the Pyodide runtime assets for static hosting. Deploy checklist for this dashboard:

- **Output**: serve the generated `dist/` directory from any static host.
- **Data**: the seed runs are inlined synthetic data — no network requests are needed at runtime.
- **Dependencies**: zero CDN dependencies; the runtime assets are emitted alongside the site, so the bundle works fully offline.

## Next steps

- Review the component model in [Components](/documents/basic/components) and the builder model in [Flow UI](/documents/basic/flow-ui).
- Check exact signatures in the [Flow UI API](/documents/api/flow) and serving options in [Serving Modes](/documents/server/serving-modes).
