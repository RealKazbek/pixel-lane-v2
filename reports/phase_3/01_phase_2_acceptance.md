# 01. Проверка критериев приёмки Phase 2

- **Сети и сценарии:** `single`, `corridor` (3 TLS), `grid3x3` (9 TLS) и `S01`–`S12` исполняемы.
- **Независимое состояние:** каждый TLS имеет собственный `PLATCController` и `TraCIStateCollector`.
- **Метрики:** включают `unfinished_trips`, `avg_depart_delay_s`, `p95_waiting_time_s`.
- **Пробел:** в `run_experiment.py` `pl_atc_v1..v3` вычисляют планы, но ещё не управляют переключением фаз через `setRedYellowGreenState`; базовые 8 алгоритмов полностью интегрированы только в одноперекрёстковом `runner.py` (`fixed`, `fixed_tuned`, `adaptive`).
