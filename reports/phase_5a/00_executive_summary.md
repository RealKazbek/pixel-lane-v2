# 00. Исполнительное резюме Phase 5A (Диагностика и PL-ATC V4)

**Phase 5A** диагностировала причины деградации V3 на сетях Алматы и реализовала **PL-ATC V4** (прогнозирование прибытия, координация соседей, ограничение шага переключения).

## Ключевые результаты
1. **Подтверждённая первопричина деградации V3:** поцикловый сброс фаз (`TLSExecutor.set_schedule` обнуляет `step_idx = 0`) и единый 90-секундный цикл без сдвигов (offsets) увеличивают время ожидания на многоперекрёстковых сетях по сравнению со штатной программой `netconvert`.
2. **PL-ATC V4 (`services/controller/pl_atc/v4.py`):** добавлены модель соседних связей (`NeighborLink`), оценка времени доезда $t_{ij} = L_{ij} / V_{\text{eff},ij}$, прогноз прибытия и ограничение изменения зелёного ($\pm 8$ с за цикл).
3. **Парные эксперименты (60 прогонов, 5 сидов × 4 алгоритма × 3 сети Алматы, 600 с):**
   - `almaty_district` (25 TLS): `pl_atc_v4` (`70.006` с) улучшил `pl_atc_v3` (`73.660` с, **-4.96%**) и `max_pressure` (`72.166` с), но уступил `fixed` (`57.680` с).
   - `almaty_corridor` (4 TLS): `pl_atc_v4` (`24.722` с) ≈ `pl_atc_v3` (`24.797` с), `fixed` (`14.531` с).
   - `almaty_single` (1 TLS): `fixed` `11.015` с, `max_pressure` `13.253` с, `pl_atc_v3` `13.628` с, `pl_atc_v4` `15.764` с.
4. **Тесты:** все `129` Python-тестов пройдены.

## Отчёты Phase 5A
- [01_phase_4_regression.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_5a/01_phase_4_regression.md) – [15_final_evaluation_plan.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/phase_5a/15_final_evaluation_plan.md)
