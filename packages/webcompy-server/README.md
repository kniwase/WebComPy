# webcompy-server

Server-side rendering, HTML generation, ASGI embedding, and JSON-RPC server dispatch for [WebComPy](https://github.com/kniwase/WebComPy).

`webcompy-server` provides the server runtime layer for WebComPy applications without requiring `webcompy-cli`:

- Server-side `ServerRenderContext` and in-memory DOM ports (`configure_server_context`, `generate_html`)
- Lightweight production ASGI serving from prebuilt artifacts (`create_prebuilt_asgi_app`, `PrebuildManifest`, `load_prebuild_manifest`, `validate_prebuild_manifest`) for CPython FaaS and threadless server-side Emscripten runtimes
- JSON-RPC HTTP, streaming, and WebSocket server endpoints (`webcompy_server.rpc`)
- Typed server response helpers (`webcompy_server.contrib`)
- CPython server data glue (`webcompy_server.data`) with optional `webcompy-server[arrow]` extra for `pyarrow` Arrow IPC extraction

This distribution is versioned in lockstep with `webcompy`.

## Documentation & Resources

- [Documentation](https://webcompy.net/documents/)
- [ASGI & Server Integration](https://webcompy.net/documents/server/asgi-integration/)
- [LLM Documentation Index (`llms.txt`)](https://webcompy.net/llms.txt) — bundles: [`llms-small.txt`](https://webcompy.net/llms-small.txt) / [`llms-full.txt`](https://webcompy.net/llms-full.txt)
- [Source Code & Discussions](https://github.com/kniwase/WebComPy)

## License

MIT License — see [LICENSE](LICENSE).
