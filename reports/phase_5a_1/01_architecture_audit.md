# 01. Аудит архитектуры

Подтверждены 3 дефекта в `TLSExecutor` (`run_experiment.py`):
1. Принудительный 90-секундный цикл вместо нативных длин `netconvert`.
2. Обнуление `step_idx = 0` в `set_schedule`.
3. Игнорирование сдвигов (offsets) из `net.xml`.
