# Project Roadmap

This roadmap describes intended development direction, not a guarantee of delivery dates. The root [README](../README.md) and phase reports document the implementation and verification evidence available in the repository.

## Current foundation

- Web digital-twin interface built with Next.js, MapLibre, and Three.js.
- FastAPI backend with WebSocket support and PostgreSQL/PostGIS integration.
- Adaptive traffic-signal control experiments (PL-ATC V1–V4) with safety interlocks.
- SUMO/TraCI simulation workflows and Almaty road-network scenarios.
- Optuna-based parameter optimization and documented comparisons.
- YOLO11/ByteTrack vehicle-detection experiments.
- ESP32/Wokwi bench-top prototype documentation.

## Next priorities

1. **Reproducibility:** make research experiments easier to install, configure, run, and compare from a clean environment.
2. **Contributor experience:** improve component-level setup instructions, test commands, and issue templates.
3. **Evaluation quality:** document assumptions, baselines, seeds, metrics, and limitations alongside benchmark results.
4. **Reliability:** strengthen integration tests and CI coverage across backend, controller, simulation, vision, and frontend components.
5. **Documentation:** keep architecture diagrams, API contracts, and hardware instructions aligned with the implementation.

## Longer-term research directions

- More robust coordination across intersections.
- Better calibration and evaluation against realistic traffic-demand scenarios.
- Clearer interfaces between traffic observations, simulation, and controller components.
- More comprehensive hardware-in-the-loop testing in a controlled environment.

## Non-goals and safety boundary

This repository does not establish that the system is certified, production-ready, or safe for controlling public traffic infrastructure. Research results and hardware prototypes are for simulation and controlled bench-top evaluation. Any future real-world deployment would require independent engineering, regulatory, operational, and safety review.
