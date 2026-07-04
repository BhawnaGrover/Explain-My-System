FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --no-cache-dir -e ".[dev,agents,frontend]"

ENV PYTHONPATH=/app/src
ENV STORAGE_ROOT=/app/data

EXPOSE 8000

CMD ["uvicorn", "explainmysystem.main:app", "--app-dir", "src", "--host", "0.0.0.0", "--port", "8000"]
