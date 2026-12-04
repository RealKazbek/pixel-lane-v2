# INVALID_FOR_SCIENTIFIC_EVALUATION

Артефакты Phase 3 (`optuna_study.db`, `calibration_summary.json`, `ablation_results.json`) признаны **недействительными для научной оценки**:
1. В `services/simulation/run_experiment.py` расчётные планы PL-ATC не применялись к светофорам SUMO через TraCI.
2. Параметры Optuna не передавались в `PLATCConfig`.

Данные файлы сохранены исключительно для диагностики. Актуальная исправленная интеграция и калибровка выполнены в `reports/phase_3_1/`.
