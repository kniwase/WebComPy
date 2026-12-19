FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml ./
RUN pip install --no-cache-dir .

COPY server.py ./
COPY sales_app/ ./sales_app/

EXPOSE 8000
CMD ["uvicorn", "server:host", "--host", "0.0.0.0", "--port", "8000"]
