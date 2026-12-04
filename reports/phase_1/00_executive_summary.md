# 00. Исполнительное резюме Phase 1

**Phase 1 (Математическая модель и алгоритм PL-ATC)** выполнена на ветке `research/pl-atc`.

## Основные результаты
1. **Научное обоснование:** проведён обзор классических и современных методов (Вебстер, Max-Pressure, Capacity-aware Max-Pressure, актуация, EMA-сглаживание, предотвращение spillback) с привязкой к первоисточникам и документациям SUMO.
2. **Типизированная модель состояния:** в `services/controller/pl_atc/models.py` статическая геометрия перекрёстка (произвольное число подходов, полос, их длин, потоков насыщения, конфликтов и фаз) отделена от динамических измерений с явным указанием происхождения (`measured`, `estimated`, `simulated`, `unavailable`).
3. **Математическая модель и варианты PL-ATC:**
   - **V1 (Geometry-aware):** учёт $K_i = \sum_j (L_{ij}/l_{\text{eff}})$ и эффективного потока насыщения $S_i$.
   - **V2 (Multi-factor):** добавлены нормализованное время ожидания, дефицит скорости и EMA-сглаживание.
   - **V3 (Network-aware):** добавлены штраф за переполнение нижестоящего участка $(1 - d_i)^k$ и политика разрешения конфликта «блокировка vs голодание» (`max_red_seconds`).
   - **V4 (Predictive):** подготовлена спецификация оценки времени доезда между перекрёстками.
4. **Тестирование:** все 104 базовых теста сохранены; добавлены 10 новых модульных тестов PL-ATC (`39/39` в `services/controller` пройдены за `0.13` с).

## Список отчётов Phase 1
- [01_literature_review.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_1/01_literature_review.md)
- [02_mathematical_model.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_1/02_mathematical_model.md)
- [03_variable_dictionary.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_1/03_variable_dictionary.md)
- [04_algorithm_variants.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_1/04_algorithm_variants.md)
- [05_safety_constraints.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_1/05_safety_constraints.md)
- [06_implementation_report.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_1/06_implementation_report.md)
- [07_test_results.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_1/07_test_results.md)
- [08_experiment_methodology.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_1/08_experiment_methodology.md)
- [09_limitations.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_1/09_limitations.md)
- [10_phase_2_roadmap.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_1/10_phase_2_roadmap.md)
