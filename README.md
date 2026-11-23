# Pixel Lane V2

A clean graduation-project foundation for intelligent traffic analysis and adaptive signal control.

## Architecture

- `apps/web`: Next.js 16 / TypeScript / Tailwind dashboard
- `services/api`: FastAPI / SQLAlchemy / PostgreSQL API
- `services/vision`: placeholder for YOLO vehicle counts (not implemented)
- `services/simulation`: placeholder for SUMO A/B experiments (not implemented)
- `services/controller`: placeholder for safe traffic-signal control (not implemented)
- `infra`: Docker-related configuration

This starter provides a working web dashboard and API with a simple health/traffic demo endpoint. **Demo values are synthetic and are not real traffic measurements.** It does not implement actual CV, SUMO control, live traffic-light actuation or reliable optimization.

## Quick start (Docker)

Prerequisite: Docker with Compose v2.

```sh
cp .env.example .env
docker compose up --build
```

Open:
- Web: http://localhost:3000
- API documentation: http://localhost:8000/docs
- API health: http://localhost:8000/api/v1/health

If Docker is not available, start services separately using `services/api/requirements.txt` and `apps/web/package.json`.

## Endpoints

- `GET /api/v1/health` — API health
- `GET /api/v1/intersections` — demo intersections
- `GET /api/v1/intersections/{intersection_id}/metrics` — synthetic demonstration traffic data

## Next implementation milestones

1. Define intersection geometry and database migrations.
2. Import OSM / connect MapLibre map.
3. Build reproducible video-processing pipeline (YOLO + tracking, counting lines, validated ground truth).
4. Add measured traffic metrics, timestamps, camera IDs and data provenance.
5. Connect SUMO through isolated simulator service and compare fixed-time vs adaptive with seeded demand.
6. Implement a constrained safe control state machine with min-green, yellow and all-red.
7. Optional: connect ESP32 to a **bench-top demo only**, never to real public traffic controllers.

## Safety

No real traffic signal should be connected to this student prototype. Adaptive timing must be evaluated in simulation and hardware models only, with fixed safety interlocks.
