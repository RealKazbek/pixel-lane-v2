# 00. Исполнительное резюме Phase 2

**Phase 2 (Интеграция PL-ATC в SUMO и мульти-перекрёстковая среда)** выполнена на ветке `research/pl-atc`.

## Ключевые результаты
1. **Регрессия Phase 1 и исправление безопасности:** пройдены все 114 базовых тестов; устранена ошибка в `services/controller/pl_atc/pressure.py`, при которой `starvation_override` мог перебивать блокировку нижестоящего участка.
2. **Адаптеры SUMO/TraCI (`services/simulation/adapters/`):**
   - `geometry_adapter.py`: автоматическое извлечение `IntersectionGeometry` для каждого светофора из `.net.xml` через `sumolib` без хардкода 4 подходов или 2 фаз.
   - `state_adapter.py`: сбор динамических измерений через `traci` без двойного подсчёта ТС.
3. **Сети и сценарии:** сгенерированы `corridor.net.xml` (3 TLS) и `grid3x3.net.xml` (9 TLS) через `netconvert`, определены 12 сценариев (`S01`–`S12`) в `scenarios_v2.py`.
4. **CLI и метрики:** реализованы `run_experiment.py` и `metrics_v2.py` (с учётом незавершённых поездок и p95 ожидания).
5. **Тестирование и прогоны:** `25/25` тестов в `services/simulation` пройдены; выполнены дымовые прогоны `pl_atc_v3` на `single`, `corridor` и `grid3x3` с `0` телепортов.

## Отчёты Phase 2
- [01_phase_1_regression.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_2/01_phase_1_regression.md)
- [02_sumo_architecture.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_2/02_sumo_architecture.md)
- [03_geometry_adapter.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_2/03_geometry_adapter.md)
- [04_traffic_state_adapter.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_2/04_traffic_state_adapter.md)
- [05_controller_integration.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_2/05_controller_integration.md)
- [06_networks_and_scenarios.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_2/06_networks_and_scenarios.md)
- [07_safety_validation.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_2/07_safety_validation.md)
- [08_preliminary_experiments.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_2/08_preliminary_experiments.md)
- [09_test_results.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_2/09_test_results.md)
- [10_limitations.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_2/10_limitations.md)
- [11_phase_3_roadmap.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_2/11_phase_3_roadmap.md)
