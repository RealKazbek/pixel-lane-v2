# 07. Результаты оптимизации Optuna

- **Хранилище:** [optuna_study.db](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3/experiments/optuna_study.db) (`study_name = pl_atc_tpe_s42`).
- **Триалы:** 20 триалов TPE, общее время `133.74` с (~`6.69` с/триал).
- **Лучшее значение:** `1.079431` (константно по всем триалам, так как `run_experiment.py` пока не пробрасывает параметры Optuna в `PLATCConfig` и не применяет фазы к TraCI).
