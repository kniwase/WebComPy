FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml server.py ./
COPY warehouse_app/ ./warehouse_app/
RUN pip install --no-cache-dir .

RUN python -m webcompy prebuild --config warehouse_app.webcompy_config --out .webcompy-build

EXPOSE 8000
CMD ["uvicorn", "server:asgi_app", "--host", "0.0.0.0", "--port", "8000"]
