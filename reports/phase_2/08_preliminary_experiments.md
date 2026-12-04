# 08. Предварительные эксперименты

Выполнены дымовые прогоны `pl_atc_v3` (300 с, `seed=1`, headless) с сохранением в [reports/phase_2/experiments/](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_2/experiments/):
- **Single (`S02`, 1 TLS):** `mean_waiting_time_s = 11.781`, `p95 = 42.0`, `completed = 103`, `unfinished = 25`, `teleports = 0`, `1.149` с.
- **Corridor (`S11`, 3 TLS):** `mean_waiting_time_s = 19.721`, `p95 = 62.0`, `completed = 108`, `unfinished = 57`, `teleports = 0`, `1.240` с.
- **Grid 3x3 (`S12`, 9 TLS):** `mean_waiting_time_s = 31.150`, `p95 = 65.0`, `completed = 131`, `unfinished = 89`, `teleports = 0`, `1.605` с.
