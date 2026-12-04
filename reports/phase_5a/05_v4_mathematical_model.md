# 05. Математическая модель PL-ATC V4 (`v4.py`)

$$P_{\text{V4}}(p) = P_{\text{eff,V3}}(p) + \eta \cdot \min\left(1, \frac{\hat{A}_p}{20}\right) + \zeta \cdot \mathbb{I}[\hat{A}_p > 2]$$
где $\eta = 0.25$, $\zeta = 0.15$, а при `blocked_downstream == True` приоритет строго равен `0.0`. Изменение зелёного между циклами ограничено `max_delta_green_s = 8` с.
