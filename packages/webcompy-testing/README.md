# webcompy-testing

Headless component testing, fake browser/network ports, ASGI test client helpers, and in-browser PyScript test runner utilities for [WebComPy](https://github.com/kniwase/WebComPy).

Key utilities exported from `webcompy_testing`:

- `TestRenderer` — Mount and interact with WebComPy components in standard Python without a browser
- Fake port implementations (`FakeBrowserDOMPort`, `FakeFetchPort`, `FakeEventSourcePort`, `FakeWebSocketPort`, `FakeAsyncSchedulerPort`, and more)
- `create_test_asgi_app` and `render_app_html` — Server-side rendering and ASGI endpoint testing helpers
- DI scope helpers and browser runner support (`webcompy_testing.browser_runner`)

This distribution is versioned in lockstep with `webcompy` and `webcompy-server`.

## Documentation & Resources

- [Documentation](https://webcompy.net/documents/)
- [Testing Guide](https://webcompy.net/documents/server/testing/)
- [LLM Documentation Index (`llms.txt`)](https://webcompy.net/llms.txt) — bundles: [`llms-small.txt`](https://webcompy.net/llms-small.txt) / [`llms-full.txt`](https://webcompy.net/llms-full.txt)
- [Source Code & Discussions](https://github.com/kniwase/WebComPy)

## License

MIT License — see [LICENSE](LICENSE).
