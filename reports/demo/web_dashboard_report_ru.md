# Отчёт о веб-дашборде симуляции трафика (`PIXEL LANE V2`)

## 1. Архитектура
- **Backend (`services/api/app/sim_manager.py`, `main.py`):** FastAPI + WebSocket (`/ws/simulation/{session_id}`), управляющий реальным headless SUMO через TraCI (`ContinuousTLSExecutor` и `PLATCController` / `PLATCV4Controller`).
- **Frontend (`apps/web/src/app/page.tsx`):** Next.js 16 + TypeScript + Tailwind CSS + **MapLibre GL JS** (локальный рендеринг GeoJSON без внешних тайлов).
- **Режим сравнения:** два синхронизированных окна карты (слева `Fixed`, справа `PL-ATC Adaptive`), инспектор светофора по клику на карте, управление `Start / Pause / Resume / Stop` и выбор сложности (`EASY`, `NORMAL`, `HARD`, `EXTREME`).

## 2. Верификация
- `services/api`: `3 passed in 0.51s`.
- `apps/web`: `npm run lint` (0 ошибок), `npx tsc --noEmit` (0 ошибок), `npm run build` (успешно).
- Локальные серверы запущены и проверены: `http://localhost:8000/api/v1/health` (`{"status":"ok"}`) и `http://localhost:3000` (`HTTP 200`).
