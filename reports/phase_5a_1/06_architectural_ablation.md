# 06. Архитектурная абляция

Переход с legacy 90s на `ContinuousTLSExecutor` снизил время ожидания:
- `almaty_single`: `13.628` с $\to$ **`3.889` с** (`pl_atc_v3_native`).
- `almaty_corridor`: `24.722` с $\to$ **`15.580` с** (`pl_atc_v4_native`).
- `almaty_district`: `70.006` с $\to$ **`54.874` с** (`pl_atc_v4_native`).

График: [architectural_ablation.png](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_5a_1/experiments/architectural_ablation.png).
