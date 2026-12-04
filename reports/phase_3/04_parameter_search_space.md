# 04. Пространство поиска параметров (`search_space.py`)

- Веса приоритета нормируются к сумме `1.0` (`normalize_weights`) для исключения вырожденных нулевых весов:
  - `raw_alpha_queue` $\in [0.1, 1.0]$, `raw_beta_demand` $\in [0.05, 1.0]$, `raw_gamma_wait` $\in [0.05, 1.0]$, `raw_delta_speed` $\in [0.0, 0.5]$.
- `spillback_exponent_k` $\in [0.5, 4.0]$.
- `ema_alpha` $\in [0.1, 0.8]$.
- `downstream_block_threshold` $\in [0.70, 0.95]$.
