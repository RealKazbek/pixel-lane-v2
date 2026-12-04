# 01. Обзор литературы (Phase 1)

1. **Оптимальное фиксированное время (Webster, 1958):**
   - *Источник:* Webster, F. V. (1958). *Traffic Signal Settings*. Road Research Technical Paper No. 39, HMSO, London.
   - *Идея:* расчёт оптимального цикла $C_0 = \frac{1.5 L + 5}{1 - Y}$ и распределение зелёного пропорционально фазовым коэффициентам нагрузки $y_i = q_i / s_i$.
   - *Заимствование в PL-ATC:* нормировка спроса на поток насыщения $a_i = \text{arrival\_rate}_i / S_i$ и пропорциональное распределение при ограничениях.

2. **Max-Pressure Control (Varaiya, 2013):**
   - *Источник:* Varaiya, P. (2013). *Max pressure control of a network of signalized intersections*. Transportation Research Part C: Emerging Technologies, 36, 177–195. DOI: `10.1016/j.trc.2013.08.014`.
   - *Идея:* максимизация пропускной способности сети за счёт учёта разницы очередей на входящем и исходящем рёбрах.
   - *Заимствование в PL-ATC:* сетевой учёт состояния нижестоящего участка (downstream occupancy) в V3.

3. **Capacity-Aware Max-Pressure и предотвращение Spillback (Xiao et al., 2014; Gregoire et al., 2015):**
   - *Источник:* Gregoire, J., Qian, X., Frazzoli, E., de La Fortelle, A., & Wongpiromsarn, T. (2015). *Capacity-Aware Backpressure Traffic Signal Control*. IEEE Transactions on Control of Network Systems, 2(2), 164–173. DOI: `10.1109/TCNS.2014.2378871`.
   - *Заимствование в PL-ATC:* нормировка очереди на ёмкость хранения $q_i = Q_i / K_i$ и нелинейный штраф $(1 - d_i)^k$ при приближении нижестоящего участка к насыщению.

4. **Актуация и SUMO TraCI:**
   - *Источник:* Eclipse SUMO Documentation — *Traffic Lights / Actuated Traffic Lights* (`https://sumo.dlr.de/docs/Simulation/Traffic_Lights.html`).
   - *Использование:* как базовый метод сравнения в будущих экспериментах Phase 2–3.

5. **Сглаживание временных рядов (EMA):**
   - *Идея:* экспоненциальное скользящее среднее $\hat{x}_t = \alpha x_t + (1 - \alpha)\hat{x}_{t-1}$ для подавления шума единичного цикла, выявленного в Phase 0.
