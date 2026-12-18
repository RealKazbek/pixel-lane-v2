# 00. Исполнительное резюме Phase 0

**Phase 0 (Восстановление окружения и воспроизведение базовой линии)** успешно завершена на ветке `research/pl-atc` (тег `phase-0-baseline`, коммит `c27cf91`).

## Ключевые результаты
1. **Окружение:** создано `.venv` (Python 3.12.15, `eclipse-sumo==1.28.0`, `sumo-data==1.28.0`, `traci==1.28.0`, `fastapi`, `ultralytics`, `pytest`), установлены зависимости `apps/web` (`npm install`, 361 пакет).
2. **Тесты:** пройдено **104/104** Python-тестов (`controller`: 29, `simulation`: 22, `vision`: 50, `api`: 3), `apps/web` (`lint`, `tsc`, `build`), а также smoke-тесты `sumo`, `netconvert` и `traci`.
3. **Воспроизведение экспериментов:** все **45 прогонов SUMO** (`S1_low`, `S2_medium`, `S3_high` × `fixed`, `fixed_tuned`, `adaptive` × 5 сидов) выполнены за `89.14` с с `0` ошибками и **полностью совпали** с историческими результатами.
4. **Алгоритмы не изменялись:** код контроллера и формулы сохранены в исходном виде.

## Отчёты и артефакты
- [01_environment.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_0/01_environment.md)
- [02_dependency_versions.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_0/02_dependency_versions.md)
- [03_test_results.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_0/03_test_results.md)
- [04_baseline_reproduction.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_0/04_baseline_reproduction.md)
- [05_performance_and_resources.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_0/05_performance_and_resources.md)
- [06_research_readiness.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_0/06_research_readiness.md)
- Артефакты экспериментов: [reports/phase_0/experiments/](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_0/experiments/)
