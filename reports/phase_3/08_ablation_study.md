# 08. Абляционное исследование (Validation Split)

Выполнено 36 прогонов (`pl_atc_v1`, `pl_atc_v2`, `pl_atc_v3` × 4 сценария × 3 сида).
График: [ablation_comparison.png](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_3/experiments/ablation_comparison.png).
Поскольку в `run_experiment.py` расчётные планы ещё не передаются в `traci.trafficlight.setRedYellowGreenState`, все три варианта показали идентичный результат (`12.2081 с`).
