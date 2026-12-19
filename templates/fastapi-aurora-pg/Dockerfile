FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml server.py ./
COPY sales_app/ ./sales_app/
RUN pip install --no-cache-dir .

EXPOSE 8000
CMD ["uvicorn", "server:host", "--host", "0.0.0.0", "--port", "8000"]
