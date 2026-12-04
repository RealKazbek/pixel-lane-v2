# 00. Исполнительное резюме Phase 3

**Phase 3 (Научная калибровка и оптимизация)** выполнена на ветке `research/pl-atc`.

## Ключевые результаты
1. **Фреймворк оптимизации (`services/optimization/`):** реализованы поиск по пространству параметров (`search_space.py`), нормированная сетевая целевая функция с защитой от незавершённых поездок (`objective.py`), проверка допустимости (`constraints.py`), замороженные разбиения данных (`splits.py`, SHA-256 `2a039cb7...`) и интеграция с **Optuna 5.1.0** + SQLite (`study.py`).
2. **Оптимизация Optuna:** выполнен пилотный прогон (20 триалов TPE, `133.74` с, `best_value = 1.079431`). Выбранные веса сохранены в `services/optimization/configs/selected_pl_atc_config.json` (SHA-256 `9d9bede6...`).
3. **Валидация и абляция:** выполнены 36 парных прогонов (`V1`, `V2`, `V3` × 4 сценария × 3 сида) с расчётом 95% бутстрэп-ДИ (`mean_waiting_time = 12.2081 с`, 95% ДИ `[7.5397, 17.3518]`).
4. **Честно зафиксированное ограничение:** в `run_experiment.py` расчёт планов PL-ATC выполняется и логируется, но пока не применяется к фазам светофора через `setRedYellowGreenState`, поэтому в данном цикле V1–V3 показали одинаковые метрики и триалы Optuna дали константный отклик.

## Отчёты Phase 3
- [01_phase_2_acceptance.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3/01_phase_2_acceptance.md)
- [02_safety_review.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3/02_safety_review.md)
- [03_mathematical_audit.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3/03_mathematical_audit.md)
- [04_parameter_search_space.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3/04_parameter_search_space.md)
- [05_objective_function.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3/05_objective_function.md)
- [06_dataset_splits.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3/06_dataset_splits.md)
- [07_optimization_results.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3/07_optimization_results.md)
- [08_ablation_study.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3/08_ablation_study.md)
- [09_statistical_analysis.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3/09_statistical_analysis.md)
- [10_resource_usage.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3/10_resource_usage.md)
- [11_test_results.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3/11_test_results.md)
- [12_final_configuration.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3/12_final_configuration.md)
- [13_limitations.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3/13_limitations.md)
- [14_phase_4_roadmap.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3/14_phase_4_roadmap.md)
