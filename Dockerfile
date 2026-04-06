FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY app/backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && \
    playwright install --with-deps chromium

COPY app/ app/
COPY .env.example .env.example

EXPOSE 8000

CMD ["uvicorn", "app.backend.src.main:app", "--host", "0.0.0.0", "--port", "8000"]
