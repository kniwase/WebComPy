# Closed-Network / Snowpark Container Services (SPCS) Deployment Template

Zero-CDN (`standalone=True`) deployment blueprint with `DBAPIConnection(scope="request")` wrapping `snowflake-connector-python` for SPCS Caller's Rights, streaming `ArrowTableBytes` over `WCPB` v1 into a background Web Worker.

## Layout & Secret Isolation

- `connections.toml.example`, `server.py`, `Dockerfile`, and `spcs_service_spec.yaml` live strictly outside `warehouse_app/`.
- `Dockerfile` runs `webcompy prebuild` during image creation so zero external CDN requests occur inside the closed network.
