# Отчёт о платформе синхронизированного сравнения PL-ATC

## 1. Архитектура
- **Две независимые симуляции SUMO/TraCI:** `services/api/app/sim_manager.py` запускает `fixed` («Обычные светофоры») и `pl_atc_v3` / `pl_atc_v4` («Адаптивные светофоры PL-ATC») с общими маршрутами OD (`services/simulation/demand_model.py`), синхронным шагом `simulationStep()` и опциональным режимом `SUMO GUI: Вкл/Выкл`.
- **Веб-дашборд (`apps/web/src/app/page.tsx`):** две синхронизированные карты Алматы (MapLibre GL JS), 2GIS-линии пробок по фактической скорости/плотности SUMO, инспектор светофоров и дорог на русском языке.

## 2. Тестирование и верификация
- `services/api`: **3 passed in 1.52s**.
- `apps/web`: `npm run lint`, `npx tsc --noEmit`, `npm run build` — **0 ошибок**.
- Локальные серверы: `http://localhost:3000` и `http://localhost:8000` запущены.
