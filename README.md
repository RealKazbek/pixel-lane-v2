# Pixel Lane V2

A clean graduation-project foundation for intelligent traffic analysis and adaptive signal control.

## Architecture

- `apps/web`: Next.js 16 / TypeScript / Tailwind dashboard
- `services/api`: FastAPI / SQLAlchemy / PostgreSQL API
- `services/vision`: YOLO11 detection, ByteTrack tracking, direction-aware counting lines, accuracy check against a manual count — [README](services/vision/README.md)
- `services/controller`: fixed and adaptive signal plans with min/max green, yellow, all-red, conflict and starvation checks — [README](services/controller/README.md)
- `services/simulation`: SUMO + TraCI experiments, fixed vs demand-tuned fixed vs adaptive, seeded and reproducible — [README](services/simulation/README.md)
- `scripts/run_pipeline.py`: end-to-end demo (video → counts → signal plan → simulations → charts)
- `docs/contracts.md`: JSON contracts between Vision, Controller, Simulation and the API
- `infra`: Docker-related configuration

The web dashboard and API serve a simple health/traffic demo endpoint. **API demo values are synthetic and are not real traffic measurements.** The analysis services run as standalone Python modules; they are not yet wired into the API. No live traffic-light actuation is implemented.

## Analysis pipeline (Vision → Controller → Simulation)

Prerequisite: Python 3.12.

```sh
python3.12 -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r requirements-analysis.txt
python scripts/run_pipeline.py --download-video
```

About 2–5 minutes on an Apple M-series laptop (`--device mps`); the first run is slower. It downloads the CC BY-SA 4.0 test video (~82 MB) and YOLO weights (~5 MB) on the first run, then:

1. detects, tracks and counts vehicles → `outputs/tracks.mp4`, `outputs/counts.json`, `outputs/counts_review.mp4`;
2. compares the count with a manual count → `outputs/evaluation.json`;
3. computes fixed and adaptive signal plans → `outputs/demo/plan_*.json`;
4. runs SUMO scenarios S1–S3 in three modes with seeds 1–3 → `outputs/demo/simulation/`;
5. writes `outputs/demo/summary.md` with all numbers and charts.

`--reuse-tracks` skips YOLO when `outputs/tracks.csv` exists, `--sumo-gui` opens a SUMO window at the end. Each module also runs on its own; see its README.

Tests (101 in total):

```sh
(cd services/vision && python -m pytest -q)
(cd services/controller && python -m pytest -q)
(cd services/simulation && python -m pytest -q)
```

### Results so far

- **Vision** (test video, 17–47 s): 17 of 19 manually counted vehicles found, no false counts (precision 1.0, recall 0.89). The two misses were hidden by foreground traffic. The manual count was made by an AI assistant and its first version mislabelled two real vehicles as false counts; it was corrected, and a human recount is still required (see the vision README).
- **Simulation** (5 seeds, 30 min each): adaptive cuts waiting time by 8–51 % against an equal-split fixed plan, but with steady demand a fixed plan tuned to the known average demand is 5–6 % better than adaptive. Details and limits: [simulation README](services/simulation/README.md).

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
3. ~~Build reproducible video-processing pipeline (YOLO + tracking, counting lines, validated ground truth).~~ Done — `services/vision`.
4. Add measured traffic metrics, timestamps, camera IDs and data provenance (needs an Almaty video with all approaches visible and a static camera).
5. ~~Connect SUMO and compare fixed-time vs adaptive with seeded demand.~~ Done — `services/simulation`. Next: time-varying (peak) demand, smoothing in adaptive, real Almaty geometry.
6. ~~Implement a constrained safe control state machine with min-green, yellow and all-red.~~ Done — `services/controller`.
7. Wire the analysis services into the API using `docs/contracts.md`.
8. Optional: connect ESP32 to a **bench-top demo only**, never to real public traffic controllers.

## Safety

No real traffic signal should be connected to this student prototype. Adaptive timing must be evaluated in simulation and hardware models only, with fixed safety interlocks.
