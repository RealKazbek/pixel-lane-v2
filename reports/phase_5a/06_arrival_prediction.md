# 06. Прогнозирование прибытия (`v4.py`)

- Время доезда: $t_{ij} = \text{clamp}(L_{ij} / \max(1.0, V_{\text{eff},ij}), 5, 120)$ с.
- Прогноз прибытия за горизонт $H = 45$ с: $\hat{A}_{ij} = q_{\text{up},i} \cdot r_{ij} \cdot \frac{H}{3600}$.
- Прогноз очереди: $\hat{Q}_j = \max(0, Q_j + \hat{A}_j - \hat{D}_j)$.
