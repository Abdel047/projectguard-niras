# Multi-stage build: lille runtime-image uden compilere, kører som almindelig bruger (ikke root).
FROM python:3.13-slim AS build
WORKDIR /build
COPY backend/requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.13-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PG_SEED_DATA=/app/data/synthetic
RUN groupadd --system app && useradd --system --gid app --no-create-home app
WORKDIR /app
COPY --from=build /install /usr/local
COPY backend/alembic.ini ./
COPY backend/migrations ./migrations
COPY backend/app ./app
COPY data/synthetic ./data/synthetic
USER app
EXPOSE 8000
# Migrationer køres før start, så skemaet altid matcher koden (roll-forward).
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers"]
