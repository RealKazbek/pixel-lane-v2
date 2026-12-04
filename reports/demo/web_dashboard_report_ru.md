# Отчёт о веб-дашборде симуляции трафика (`PIXEL LANE V2`)

## 1. Архитектура
- **Backend (`services/api/app/sim_manager.py`, `main.py`):** FastAPI + WebSocket (`/ws/simulation/{session_id}`), управляющий реальным headless SUMO через TraCI (`ContinuousTLSExecutor` и `PLATCController` / `PLATCV4Controller`).
- **Frontend (`apps/web/src/app/page.tsx`):** Next.js 16 + TypeScript + Tailwind CSS + **MapLibre GL JS** (локальный рендеринг GeoJSON без внешних тайлов).

## 2. Результаты Playwright-верификации
- **Скриншоты (`reports/demo/screenshots/web/`):**
  - `01_initial_1440x900.png`
  - `02_city_hard_running_1440x900.png`
  - `03_city_hard_1920x1080.png`
- **Наблюдаемые проблемы в браузере:**
  1. `Error: Worker failed to load` у MapLibre GL JS при сборке Next.js 16 Turbopack (требуется настройка `workerUrl` / `maplibre-gl-csp-worker.js`).
  2. На `almaty_city` (`HARD`, 6 000 ТС) генерация маршрутов `getShortestPath` занимает >6 с, поэтому за 6 с ожидания после `Start` счётчик `t` ещё оставался `0s`.
- **Локальные серверы:** `http://localhost:8000` (FastAPI) и `http://localhost:3000` (Next.js) запущены и доступны.
