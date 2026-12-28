---
title: Hello World
description: Minimal WebComPy application demonstrating @define_component, ComponentContext, webcompy.elements tag factories, and WebComPyApp bootstrapping.
---

# Hello World

This example shows the smallest complete WebComPy application running in an isolated Pyodide runtime: a single Light DOM component mounted at `#webcompy-app` with zero JavaScript boilerplate.

Use this structure when checking your environment, testing a standalone widget, or starting a minimal single-view app without routing.

## What this demonstrates

- **Function component definition**: `@define_component("hello-world-app")` registers a Light DOM custom element wrapping the returned virtual elements cleanly (or omit the argument to derive the tag from the function name).
- **Declarative elements**: `div[h1["Hello WebComPy!"]]` constructs typed elements directly in Python with lowercase tag factories from `webcompy.elements` and no string templates.
- **Browser bootstrap**: Creating `app = WebComPyApp(root_component=HelloWorld)` and calling `app.run()` mounts the component inside the page's `#webcompy-app` container.

## Key mechanisms and how to adapt

1. **Swap to derived tag names**: Rename `@define_component("hello-world-app")` to `@define_component()` when the PascalCase-to-kebab name (`<hello-world>`) already has a hyphen and matches your desired custom element tag.
2. **Add local reactive state**: Introduce `count = use_state(lambda: 0)` inside the function body and bind an `on_click=` handler to make the view interactive.
3. **Add component CSS**: Pass `cls=` from `webcompy.css` (for example `@define_component(cls=css(color="var(--color-accent)"))` or `StyleSheet` rules applied through `cls=`) so deterministic `.wc-<hash8>` rules emit into `@layer app` without leaking outside the component.

## Next steps

- Continue to [ToDo List](/documents/examples/todo) for `webcompy.elements`, `slot()`, `with reactive_view:`, reactive lists, filtering, and child components.
- Learn component props, slots, and lifecycle hooks in [Components](/documents/basic/components) and [What is WebComPy](/documents/getting-started/what-is-webcompy).
- Follow the multi-step build guide in [Guides Overview](/documents/guides/overview).
