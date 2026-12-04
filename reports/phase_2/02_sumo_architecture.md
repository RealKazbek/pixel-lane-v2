# 02. Архитектура интеграции с SUMO

Модули `services/simulation/`:
- `adapters/geometry_adapter.py` — статическое извлечение геометрии из `.net.xml`.
- `adapters/state_adapter.py` — пошаговый сбор состояния через TraCI.
- `networks_gen.py` — генерация `corridor.net.xml` и `grid3x3.net.xml` через `netconvert`.
- `scenarios_v2.py` — сценарии `S01`–`S12` и генерация `.rou.xml`.
- `metrics_v2.py` — расширенные метрики (`tripinfo.xml`, включая `unfinished_trips` и `p95_waiting_time_s`).
- `run_experiment.py` — единый CLI для запуска экспериментов.
