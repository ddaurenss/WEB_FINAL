FROM python:3.13-slim AS builder
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.13-slim AS runtime
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --from=builder /install /usr/local
COPY . .
RUN useradd --create-home --uid 10001 app && mkdir -p /data/videos && chown -R app:app /app /data/videos
USER app
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && python bootstrap.py && uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1"]
