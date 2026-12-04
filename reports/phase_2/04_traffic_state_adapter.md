# 04. Адаптер динамического состояния (`state_adapter.py`)

`TraCIStateCollector` на каждом шаге симуляции:
- собирает уникальные ID ТС на входящих рёбрах (`_seen_vehicles`) без двойного подсчёта между шагами;
- обновляет длительность красного сигнала (`_red_duration`);
- в конце интервала формирует `DynamicTrafficState` с мгновенными (`halting`, `avg_speed`, `occupancy`), интервальными (`vehicle_count`, `arrival_rate_vph`) и сетевыми (`downstream_occupancy_ratio`) метриками.
