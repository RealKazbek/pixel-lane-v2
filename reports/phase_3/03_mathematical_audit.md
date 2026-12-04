# 03. Аудит математической реализации

| Параметр | Классификация | Где задан |
|---|---|---|
| `alpha_queue`, `beta_demand`, `gamma_wait`, `delta_speed` | Калибруемый | `PLATCConfig` / `search_space.py` |
| `spillback_exponent_k`, `ema_alpha`, `downstream_block_threshold` | Калибруемый | `PLATCConfig` / `search_space.py` |
| `effective_vehicle_length_m` (`6.5` м), `wait_ref_seconds` (`60` с) | Фиксированное физ. допущение | `PLATCConfig` |
| `min_green_seconds`, `max_green_seconds`, `max_red_seconds`, `yellow`, `all_red` | Жёсткое ограничение безопасности | `safety.py` |
