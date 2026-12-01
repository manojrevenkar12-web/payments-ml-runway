FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY config ./config
RUN pip install --no-cache-dir ".[mlflow]" && useradd -u 10001 runway
USER 10001
ENV RUNWAY_CONFIG=/app/config
EXPOSE 8750
CMD ["uvicorn", "runway.core.serving:app", "--host", "0.0.0.0", "--port", "8750"]
