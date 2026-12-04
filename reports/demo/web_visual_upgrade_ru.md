# Отчёт о визуальном обновлении веб-дашборда (`PIXEL LANE V2`)

## 1. Реализованные улучшения
- **Базовая карта Алматы:** подключена векторная карта `https://tiles.openfreemap.org/styles/dark` (улицы, кварталы, парки, здания, названия улиц) с автоматическим центрированием (`fitBounds`) на `almaty_city` (142 TLS).
- **Конфигурация по умолчанию:** `almaty_city` (142 TLS), `HARD` (6 000 ТС), `Compare (Fixed vs PL-ATC V3)`, скорость `10x`.
- **Синхронизация и режимы отображения:** синхронизированные камеры левого (`Fixed`, циан) и правого (`PL-ATC Adaptive`, изумруд) окон, переключение в полноэкранный режим, переключатель `2D/3D` и скрытие/показ ТС.
- **Метрики:** скорость в `км/ч`, среднее время ожидания, активные/завершённые ТС и бейдж разницы `Wait Δ`.

## 2. Playwright-верификация
- **Ошибки консоли:** `0` (`[]`).
- **Скриншоты (`reports/demo/screenshots/web/`):**
  - [04_basemap_city_overview_1440x900.png](file:///Users/kazbek/Projects/pixel-lane-v2/reports/demo/screenshots/web/04_basemap_city_overview_1440x900.png)
  - [05_side_by_side_hard_1440x900.png](file:///Users/kazbek/Projects/pixel-lane-v2/reports/demo/screenshots/web/05_side_by_side_hard_1440x900.png)
- **Локальные серверы:** `http://localhost:3000` и `http://localhost:8000` запущены.
