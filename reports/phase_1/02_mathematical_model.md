# 02. Математическая модель PL-ATC (Phase 1)

## 1. Ёмкость хранения и поток насыщения
Для каждого входящего ребра $i$ с множеством полос $J_i$:
$$K_i = \max\left(K_{\min}, \sum_{j \in J_i} \frac{L_{ij}}{l_{\text{eff}}}\right) \quad [\text{ТС}]$$
где $L_{ij}$ — длина полосы $j$ [м], $l_{\text{eff}} = 6.5$ м — эффективная длина ТС с дистанцией, $K_{\min} = 1.0$ ТС (защита от деления на ноль).

Эффективный поток насыщения ребра $i$:
$$S_i = \sum_{j \in J_i} S_{ij} \cdot \eta_{ij}, \quad \eta_{ij} = \begin{cases} 0.85, & \text{если полоса совмещённая (shared)} \\ 1.0, & \text{иначе} \end{cases} \quad [\text{ТС/ч}]$$

## 2. Нормированные слагаемые давления (все в $[0, 1]$)
1. **Нормированная очередь:** $q_i = \min\left(\frac{Q_i}{K_i}, 1.0\right)$.
2. **Отношение спроса к пропускной способности:** $a_i = \min\left(\frac{\lambda_i}{1.5 \cdot S_i}, 1.0\right)$, где $\lambda_i$ — интенсивность прибытия [ТС/ч].
3. **Нормированное время ожидания:** $w_i = \min\left(\frac{W_i}{W_{\text{ref}}}, 1.0\right)$, $W_{\text{ref}} = 60.0$ с.
4. **Дефицит скорости:** $s_i = 1 - \min\left(\frac{V_i}{V_{\text{limit},i}}, 1.0\right)$.

## 3. Функция приоритета фазы $p$
Для критического подхода $i^* \in \text{approaches}(p)$:
$$P_{\text{raw}}(p) = \max_{i \in \text{approaches}(p)} \left(\alpha q_i + \beta a_i + \gamma w_i + \delta s_i\right)$$
С учётом состояния нижестоящего участка $d_p = \max_{i} d_i \in [0, 1]$:
$$P_{\text{eff}}(p) = \begin{cases} 0, & \text{если } d_p \ge d_{\text{block}} \text{ и } r_p < r_{\max} \\ \max(0.05, 0.1 \cdot P_{\text{raw}}(p)), & \text{если } d_p \ge d_{\text{block}} \text{ и } r_p \ge r_{\max} \\ P_{\text{raw}}(p) \cdot (1 - d_p)^k, & \text{иначе} \end{cases}$$

## 4. Числовой пример
Пусть $\alpha=0.45, \beta=0.25, \gamma=0.20, \delta=0.10, k=2.0$:
- Подход `north`: $L=250$ м, 2 полосы $\Rightarrow K = 500/6.5 \approx 76.92$ ТС. При $Q=15$ ТС, $\lambda=900$ ТС/ч ($S=3600$), $W=30$ с, $V=6.94$ м/с ($V_{\lim}=13.89$):
  - $q = 15/76.92 = 0.195$, $a = 900/(1.5\cdot 3600) = 0.167$, $w = 30/60 = 0.50$, $s = 1 - 0.5 = 0.50$.
  - $P_{\text{raw}} = 0.45(0.195) + 0.25(0.167) + 0.20(0.50) + 0.10(0.50) = 0.279$.
  - При $d = 0.20$: $P_{\text{eff}} = 0.279 \cdot (0.8)^2 = 0.179$.
