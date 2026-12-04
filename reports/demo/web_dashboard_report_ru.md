# Отчёт о веб-дашборде симуляции трафика (`PIXEL LANE V2`)

## 1. Устранённые блокеры
1. **MapLibre Web Worker (`Error: Worker failed to load`):** скопирован `maplibre-gl-worker.mjs` в `apps/web/public/maplibre-gl-csp-worker.js` и вызван `maplibregl.setWorkerUrl("/maplibre-gl-csp-worker.js")`. Ошибки консоли: **`0`**.
2. **Генерация 6 000 маршрутов `almaty_city` HARD:** добавлено постоянное кэширование маршрутов в `/tmp/pixel_lane_routes_cache/` и явные состояния жизненного цикла (`preparing_routes`, `initializing_sumo`, `running`, `paused`). Холодный старт (генерация): `5.62` с; кэшированный старт до `running`: **`3.19` с**.

## 2. Результаты Playwright-верификации (`almaty_city`, `HARD`, `6 000` ТС)
- **Ошибки консоли:** `0` (`[]`).
- **Достигнутое время симуляции:** `t = 103s`, статус `running`.
- **Панель Fixed:** `Active: 171`, `Wait: 1.12s`, `Speed: 10.31 m/s`.
- **Панель PL-ATC V3:** `Active: 170`, `Wait: 1.11s`, `Speed: 10.38 m/s`.
- **Скриншоты:** `reports/demo/screenshots/web/01_initial_1440x900.png`, `02_city_hard_running_1440x900.png`, `03_city_hard_1920x1080.png`.
- **Статус:** **READY**.
