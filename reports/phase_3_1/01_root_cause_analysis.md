# 01. Анализ первопричин (Root Cause Analysis)

1. `services/simulation/run_experiment.py`: отсутствовал параметр `controller_params` и вызов `traci.trafficlight.setRedYellowGreenState(tls_id, ...)`.
2. `services/optimization/study.py`: `objective_fn` не передавал `params` в `run_single_experiment`.
3. Артефакты Phase 3 помечены как `INVALID_FOR_SCIENTIFIC_EVALUATION.md`.
