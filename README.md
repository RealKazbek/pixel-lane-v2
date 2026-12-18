# Pixel Lane — Intelligent Urban Traffic Control & Digital Twin

**Pixel Lane** is a graduation (diploma) project for intelligent urban traffic analysis, adaptive signal control (**PL-ATC V1–V4**), microscopic traffic simulation (**SUMO + TraCI**) on real **Almaty** road networks, **YOLO11 + ByteTrack** computer vision, **Optuna** hyperparameter optimization, and **ESP32 / Wokwi** hardware-in-the-loop prototyping.

---

## System Architecture

```mermaid
flowchart LR
    subgraph Vision["Computer Vision (services/vision)"]
        V1[YOLO11 Detection] --> V2[ByteTrack Tracking] --> V3[Direction-Aware Counting]
    end

    subgraph Control["Adaptive Control (services/controller)"]
        C1[PL-ATC V1-V4] --> C2[Safety Interlocks: Min/Max Green, Yellow, All-Red]
    end

    subgraph Sim["Simulation & Optimization"]
        S1[SUMO + TraCI] --> S2[Almaty OSM Networks]
        S3[Optuna Tuning] --> C1
    end

    subgraph Platform["Web Digital Twin & API"]
        API[FastAPI + WebSocket] --> DB[(PostgreSQL + PostGIS)]
        WEB[Next.js 16 + MapLibre 3D] <--> API
    end

    subgraph Hardware["Hardware Prototype (hardware/wokwi-r03)"]
        ESP[ESP32 Firmware] --> WOK[Wokwi R03 Traffic Light Model]
    end

    Vision --> Control
    Control <--> Sim
    Sim <--> API
    API -.-> Hardware
```

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend (Digital Twin)** | Next.js 16 (Turbopack), React, TypeScript, Tailwind CSS, MapLibre GL, Three.js |
| **Backend API** | FastAPI, Uvicorn, WebSockets, SQLAlchemy, Pydantic |
| **Database** | PostgreSQL 16 + PostGIS 3.4 |
| **Adaptive Control** | Python 3.12, PL-ATC (V1–V4), Fixed & Actuated Signal Plans |
| **Simulation** | Eclipse SUMO, TraCI, OpenStreetMap (OSM) Almaty Networks |
| **Optimization** | Optuna (multi-objective hyperparameter calibration) |
| **Computer Vision** | Ultralytics YOLO11, ByteTrack, OpenCV |
| **Hardware & IoT** | ESP32 (PlatformIO / Arduino), Wokwi Simulator, Custom Traffic Light Chips |
| **Infrastructure** | Docker, Docker Compose v2, Pytest |

---

## Screenshots

| 3D Digital Twin (Almaty) | Side-by-Side Comparison |
| :---: | :---: |
| ![3D Digital Twin](reports/demo/screenshots/web/08_3d_digital_twin_ru.png) | ![Side-by-Side Comparison](reports/demo/screenshots/web/05_side_by_side_hard_1440x900.png) |

| City Congestion Overview | PL-ATC V3 vs V4 (Almaty) |
| :---: | :---: |
| ![City Congestion](reports/demo/screenshots/web/10_2gis_congestion_ru.png) | ![PL-ATC V3 vs V4](reports/phase_5a/experiments/v3_vs_v4_almaty.png) |

---

## Repository Structure

```text
pixel-lane-v2/
├── apps/web/                  # Next.js 16 + MapLibre 3D + Three.js Digital Twin UI
├── services/
│   ├── api/                   # FastAPI + WebSocket + PostGIS backend
│   ├── controller/            # PL-ATC V1–V4 adaptive signal control & safety interlocks
│   ├── simulation/            # SUMO + TraCI runners, Almaty networks, scenarios
│   ├── optimization/          # Optuna hyperparameter search & ablation studies
│   └── vision/                # YOLO11 + ByteTrack vehicle detection & counting
├── hardware/wokwi-r03/        # ESP32 firmware (PlatformIO), Wokwi diagrams & pinouts
├── scripts/                   # End-to-end pipeline, demo scripts, dev helpers
├── docs/                      # Architecture & JSON data contracts
├── reports/                   # Phase 2–5a research reports, audits, & benchmarks
├── docker-compose.yml         # PostgreSQL/PostGIS, FastAPI, and Next.js stack
└── requirements-analysis.txt  # Python dependencies for analysis & simulation
```

---

## Installation & Quick Start

### 1. Docker Compose (Full Stack)

Prerequisite: Docker with Compose v2.

```bash
cp .env.example .env   # if present, or configure environment variables
docker compose up --build
```

- **Web Dashboard**: `http://localhost:3000`
- **API Docs (Swagger)**: `http://localhost:8000/docs`
- **API Health**: `http://localhost:8000/api/v1/health`

### 2. Local Development (Python + Node.js)

**Backend & Analysis Services (Python 3.12):**
```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-analysis.txt
```

**Frontend (Next.js):**
```bash
cd apps/web
npm install
npm run dev
```

---

## Simulation & Optimization Instructions

### End-to-End Analysis Pipeline (Vision → Controller → Simulation)
```bash
python scripts/run_pipeline.py --download-video
```
This runs YOLO11 + ByteTrack on the test video, computes fixed vs. adaptive signal plans, executes SUMO scenarios, and outputs charts and summaries to `outputs/demo/`.

### Running SUMO & Almaty Scenarios
See [`services/simulation/README.md`](services/simulation/README.md) for detailed instructions on running seeded SUMO + TraCI experiments across synthetic grids and Almaty OSM networks (`almaty_full.net.xml`).

---

## Hardware Integration (ESP32 & Wokwi)

The [`hardware/wokwi-r03/`](hardware/wokwi-r03/README.md) directory contains the **R03** intersection hardware prototype:
- **Firmware**: PlatformIO-based ESP32 controller (`platformio.ini`, `src/`)
- **Simulation**: Wokwi circuit diagram (`diagram.json`, `wokwi.toml`, `chips/`)
- **Physical Model Blueprints**: Pinout tables (`head_pinout.csv`), layout schematics (`r03-layout.svg`, `r03-layout.png`, `layout.json`), and test results (`TEST_RESULTS.md`).

> **Safety Notice:** No real public traffic signal controller should ever be connected to this student prototype. All adaptive timing is evaluated strictly in simulation and bench-top hardware models with fixed safety interlocks.

---

## Research Methodology & Verified Results

The project was developed and validated iteratively across five documented phases in [`reports/`](reports/):
- **Phase 2** ([`reports/phase_2/`](reports/phase_2/)): SUMO + TraCI integration, geometry/traffic-state adapters, and safety validation.
- **Phase 3** ([`reports/phase_3/`](reports/phase_3/)): Optuna hyperparameter optimization, objective functions, and ablation studies.
- **Phase 4** ([`reports/phase_4/`](reports/phase_4/)): OpenStreetMap (OSM) import pipeline and Almaty road network calibration.
- **Phase 5a** ([`reports/phase_5a/`](reports/phase_5a/)): PL-ATC V4 arrival prediction, network coordination, and V3 vs. V4 Almaty benchmarks.
- **System Audit** ([`reports/audit/`](reports/audit/)): Comprehensive code, vision, simulation, and graduation readiness audits.

### Automated Test & Build Verification
- **Python Test Suites** (`pytest`): **135 tests passed**
  - `services/api`: 3 passed
  - `services/controller`: 41 passed
  - `services/optimization`: 4 passed
  - `services/simulation`: 37 passed
  - `services/vision`: 50 passed
- **Frontend Production Build** (`apps/web`): `npm run build` (Next.js 16.0.1 Turbopack) **succeeded**.

---

## Team Contributions

- **Kazbek (`RealKazbek`)** — System Architecture, PL-ATC V1–V4 Algorithms, SUMO/TraCI & Almaty Network Simulation, Optuna Optimization, FastAPI Backend, Next.js 3D Digital Twin, and ESP32/Wokwi Hardware Integration.

---

## License

This project is licensed under the terms of the [LICENSE](LICENSE) file.
