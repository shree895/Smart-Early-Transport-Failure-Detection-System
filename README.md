# Smart Transport Failure Detection

Phase 1 establishes the development foundation: a FastAPI service, PostgreSQL/TimescaleDB/PostGIS database configuration, Redis, MQTT, health checks, and an initial asset API.

## Local setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
Copy-Item .env.example .env
docker compose -f infrastructure\docker-compose.yml up -d
uvicorn app.main:app --app-dir backend --reload
```

API documentation is available at `http://localhost:8000/docs`.

## Phase 3 stream processing

The processing endpoint accepts one telemetry event and runs feature generation, rules, and an optional ML prediction:

```powershell
curl -Method POST http://localhost:8000/api/v1/stream/process `
  -ContentType 'application/json' `
  -Body '{"timestamp":"2026-12-27T08:00:00Z","asset_code":"BUS-001","sensor_type":"vibration","value":12.5,"unit":"mm_s"}'
```

Redis Streams integration is implemented in `backend/app/streaming.py`. The `AnomalyPredictionService` uses Isolation Forest until confirmed failure labels are available for supervised training.

## Phase 4 risk alerts

Risk evaluation combines rule score, ML score, asset criticality, and service impact:

```powershell
curl -Method POST "http://localhost:8000/api/v1/risk/evaluate?asset_criticality=5&service_impact=5" `
  -ContentType 'application/json' `
  -Body '{"timestamp":"2026-12-27T08:00:00Z","asset_code":"BUS-001","sensor_type":"vibration","value":12.5,"unit":"mm_s"}'
```

Available risk endpoints:

```text
POST /api/v1/risk/evaluate
GET  /api/v1/risk/alerts
POST /api/v1/risk/alerts/{alert_id}/acknowledge
```

## Tests

```powershell
pytest -q
```

