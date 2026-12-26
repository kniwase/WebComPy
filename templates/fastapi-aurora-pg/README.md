# FastAPI + PostgreSQL / AWS Aurora Deployment Template

Production blueprint combining a FastAPI host application, `DataServerPlugin`, and `AsyncClientConnection` wrapping `SQLAlchemy AsyncEngine` (PostgreSQL / AWS Aurora) with a browser-packaged WebComPy UI (`sales_app/`).

## Layout & Secret Isolation

- `connections.toml.example` and `server.py` live strictly at the project root **outside** `sales_app/`, so credentials and server-only drivers (`sqlalchemy`, `asyncpg`, `webcompy_server.data`) never enter browser bundles.
- `sales_app/` contains only pure-Python contracts (`contracts.py`), UI components (`app.py`), and build config (`webcompy_config.py`).

## Quick Start

```bash
cp connections.toml.example connections.toml
export DATABASE_URL="postgresql+asyncpg://postgres:postgres@localhost:5432/sales"
docker compose up --build
```
