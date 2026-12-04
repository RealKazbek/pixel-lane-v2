# Отчёт о модели транспортного спроса Origin-Destination (OD)

## 1. Реализация (`services/simulation/demand_model.py`)
- **Точки входа и выхода (`_entry_exit_edges`):** ТС генерируются только на граничных/магистральных входах сети и направляются к валидным выходам по связным маршрутам (`net.getShortestPath`).
- **Взвешивание по иерархии дорог:** вероятность выбора входа/выхода пропорциональна пропускной способности (`lane_count * speed_limit`).
- **Профили времени суток (`TIME_PROFILES`):** `morning_peak`, `evening_peak`, `daytime`, `nighttime` с минимальным интервалом (`min_headway_s = 0.2` с) и безопасной вставкой SUMO (`departLane="best"`, `departSpeed="max"`).
- **Интерфейс для Computer Vision:** `from_cv_counts(cv_counts)` для будущей интеграции с подсчётом ТС с камер.
- **Важно:** весь спрос является синтетическим и не выдаётся за реальные замеры трафика Алматы.

## 2. Тестирование
- `services/simulation/tests/test_demand_model.py`: **2 passed in 0.18s** (детерминированность, профили, CV-интерфейс).
