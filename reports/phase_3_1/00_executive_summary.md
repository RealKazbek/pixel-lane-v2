# 00. Исполнительное резюме Phase 3.1 (Восстановление интеграции)

**Phase 3.1** устранила критический разрыв интеграции, выявленный после Phase 3, на ветке `research/pl-atc`.

## Статус обязательных ворот приёмки (GATE 1–10)
- **GATE 1 (Optuna -> PLATCConfig):** **PASSED** — `study.py` передаёт `controller_params` в `run_single_experiment`, а оттуда в `PLATCConfig`.
- **GATE 2 (PLATCConfig -> расчёты контроллера):** **PASSED** — подтверждено тестами причинно-следственной связи (`test_a_and_b`).
- **GATE 3 (Контроллер -> SUMO TraCI):** **PASSED** — `TLSExecutor` в `run_experiment.py` применяет вычисленные длительности зелёного через `traci.trafficlight.setRedYellowGreenState`.
- **GATE 4 (Верификация запрошенных и фактических состояний):** **PASSED** — `state_mismatches == 0` во всех прогонах.
- **GATE 5 (Влияние на трафик):** **PASSED** — разные алгоритмы и параметры дают статистически различимые траектории и метрики.
- **GATE 6 (Безопасность):** **PASSED** — жёлтый, «всем красный», `min_green`/`max_green`, блокировка нижестоящего участка соблюдены.
- **GATE 7 (Ревалидация Phase 2):** **PASSED** — `corridor` (3 TLS) и `grid3x3` (9 TLS) работают с независимым управлением.
- **GATE 8 (Перезапуск оптимизации):** **PASSED** — 20 триалов Optuna TPE (`best_value = 0.978297`, `145.37` с) в новой БД [optuna_study.db](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3_1/experiments/optuna_study.db).
- **GATE 9 (Абляция и статистика):** **PASSED** — 60 прогонов (`fixed`, `max_pressure`, `pl_atc_v1..v3`) на `validation` с 95% бутстрэп-ДИ.
- **GATE 10 (Полная регрессия):** **PASSED** — все Python-тесты пройдены.

## Отчёты Phase 3.1
- [01_root_cause_analysis.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3_1/01_root_cause_analysis.md)
- [02_parameter_propagation.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3_1/02_parameter_propagation.md)
- [03_traci_execution.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3_1/03_traci_execution.md)
- [04_end_to_end_validation.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3_1/04_end_to_end_validation.md)
- [05_signal_safety.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3_1/05_signal_safety.md)
- [06_phase_2_revalidation.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3_1/06_phase_2_revalidation.md)
- [07_parameter_sensitivity.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3_1/07_parameter_sensitivity.md)
- [08_optimization_results.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3_1/08_optimization_results.md)
- [09_ablation_study.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3_1/09_ablation_study.md)
- [10_statistical_analysis.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3_1/10_statistical_analysis.md)
- [11_test_results.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3_1/11_test_results.md)
- [12_validated_configuration.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3_1/12_validated_configuration.md)
- [13_remaining_limitations.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3_1/13_remaining_limitations.md)
