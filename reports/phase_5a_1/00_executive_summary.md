# 00. Исполнительное резюме Phase 5A.1 (Восстановление архитектуры исполнения)

**Phase 5A.1** заменила принудительный 90-секундный цикл со сбросом фаз на непрерывный, учитывающий нативные циклы и сдвиги (offsets) исполнитель `ContinuousTLSExecutor` ([continuous_executor.py](file:///Users/kazbek/Projects/pixel-lane-v2/services/simulation/continuous_executor.py)).

## Статус ворот приёмки (GATE 1–12)
- **GATE 1 (Эквивалентность исполнения / Parity):** **PASSED** (`test_execution_parity_almaty_single`: `s_native == s_exec` на каждом шаге, идентичные метрики).
- **GATE 2–4 (Отказ от 90 с, сброса `step_idx`, поддержка индивидуальных циклов и offsets):** **PASSED**.
- **GATE 5–7 (Реальное управление TraCI, архитектурная абляция, 9 алгоритмов):** **PASSED**.
- **GATE 8–12 (Безопасность, 45 парных прогонов, регрессия `130/130`, защита `final_evaluation`):** **PASSED**.

## Ключевые результаты (5 сидов, 600 с)
- `almaty_single`: `native_fixed` `4.473` с vs `pl_atc_v3_native` **`3.889` с** (**-13.1%**), `pl_atc_v4_native` `4.968` с.
- `almaty_corridor`: `native_fixed` `12.546` с vs `pl_atc_v4_native` **`15.580` с** (**-37.0%** к legacy `24.722` с).
- `almaty_district` (25 TLS): `native_fixed` `50.064` с vs `pl_atc_v4_native` **`54.874` с** (**-21.6%** к legacy `70.006` с).
