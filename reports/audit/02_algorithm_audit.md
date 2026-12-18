# 02. Аудит алгоритма управления трафиком

## 1. Реализованные алгоритмы
В `services/controller/` реализованы два алгоритма расчёта светофорного плана на один цикл:
1. **Фиксированный (`services/controller/fixed.py`, `phases.py`):** равное распределение доступного зелёного времени между фазами (или использование `fixed_green_seconds` из конфига).
2. **Адаптивный (`services/controller/adaptive.py`):** пропорциональное распределение общего зелёного времени цикла $G_{\text{total}}$ по критической нагрузке фаз с ограничением `[min_green_seconds, max_green_seconds]` и округлением методом наибольших остатков.

## 2. Математические формулы, переменные и единицы измерения

### Конфигурация и ограничения (`services/controller/phases.py:28-48`)
- $C = \text{cycle\_seconds}$ [с] — длительность цикла (в `config.example.json`: `90` с).
- $y = \text{yellow\_seconds}$ [с] — длительность жёлтого сигнала (`3` с).
- $r_{\text{all}} = \text{all\_red\_seconds}$ [с] — длительность «всем красный» (`2` с).
- $g_{\min} = \text{min\_green\_seconds}$ [с] (`15` с), $g_{\max} = \text{max\_green\_seconds}$ [с] (`60` с), $r_{\max} = \text{max\_red\_seconds}$ [с] (`80` с).
- $n = |\text{phases}|$ — количество фаз (`2`: `north_south`, `east_west`).
- Время очистки на фазу (`phases.py:41-43`): $t_{\text{clear}} = y + r_{\text{all}}$ (`5` с).
- Суммарное распределяемое зелёное время (`phases.py:46-48`):
  $$G_{\text{total}} = C - n \cdot (y + r_{\text{all}})$$
  (в `config.example.json`: $90 - 2 \cdot 5 = 80$ с).

### Фиксированный алгоритм (`phases.py:107-111`)
$$g_i = \lfloor G_{\text{total}} / n \rfloor + \mathbb{1}[i < (G_{\text{total}} \bmod n)]$$
(для `config.example.json`: `40` с и `40` с).

### Адаптивный алгоритм (`services/controller/adaptive.py:46-160`)
1. **Приведённый спрос по направлению** (`approach_demand`, `adaptive.py:46-70`):
   - $c_a \ge 0$ [ТС] — `vehicle_counts[a]`, $q_a \ge 0$ [ТС] — опционально `queue_length[a]`, $T > 0$ [с] — `interval_seconds`.
   - $v_a = c_a + 1.0 \cdot q_a$ [ТС] (`adaptive.py:66-68`).
   - $D_a = v_a \times \frac{3600.0}{T}$ [ТС/ч] (`adaptive.py:70`).
2. **Нагрузка фазы** (`phase_loads`, `adaptive.py:73-82`):
   $$L_p = \max_{a \in \text{approaches}(p)} D_a \quad [\text{ТС/ч}]$$
3. **Непрерывное распределение зелёного** (`allocate_greens`, `adaptive.py:85-117`):
   - Подбирается множитель $\lambda \ge 0$ методом бисекции (200 итераций) так, чтобы:
     $$\sum_p \text{clamp}(\lambda \cdot L_p) = G_{\text{total}}, \quad \text{clamp}(x) = \min(g_{\max}, \max(g_{\min}, x))$$
   - $s_p = \text{clamp}(\lambda \cdot L_p)$ [с].
4. **Целочисленное округление (метод наибольших остатков)** (`adaptive.py:119-135`):
   - $g_p = \max(g_{\min}, \min(g_{\max}, \lfloor s_p + 10^{-6} \rfloor))$, остаток `leftover = G_total - sum(g_p)` распределяется по $\pm 1$ с в порядке убывания дробной части `s_p - g_p`.
5. **Отказоустойчивость (`calculate_signal_plan`, `adaptive.py:138-160`):**
   - При `TrafficDataError`, `sum(L_p) == 0` или нарушении `check_plan_safety(plan, cfg)` происходит откат на `fixed_fallback`.

## 3. Независимая конфигурация светофоров
- Функции `calculate_signal_plan(traffic_data, config)` и `fixed_signal_plan(config)` принимают `config: dict` на каждый вызов (`phases.py:28-38` привязан к `intersection_id`).
- Разные перекрёстки могут иметь разные конфиги, но **единого менеджера/координатора нескольких перекрёстков нет**, а направления жёстко ограничены `("north", "south", "east", "west")` (`phases.py:18`).

## 4. Матрица учёта параметров

| Параметр | Статус | Детали и ссылки |
|---|---|---|
| Количество ТС | **Полностью** | `vehicle_counts` по направлениям (`adaptive.py:50-70`) |
| Длина очереди | **Частично** | `queue_length` суммируется 1:1 с `vehicle_counts` (`adaptive.py:66-68`) |
| Количество полос | **Отсутствует** | Не учитывается контроллером (`services/controller/README.md:139`) |
| Длина дороги и полос | **Отсутствует** | Только в геометрии SUMO (`intersection.net.xml:84-113`) |
| Пропускная способность дороги | **Отсутствует** | Нет в контроллере и симуляции |
| Скорость ТС | **Отсутствует** | Только в SUMO-выводе `average_speed_mps` (`metrics.py:9`) |
| Время ожидания | **Отсутствует** | В контроллере только верхний предел `max_red_seconds` (`phases.py:140-143`) |
| Интенсивность прибытия | **Частично** | Считается за последний интервал без сглаживания (`adaptive.py:70`) |
| Поток насыщения | **Отсутствует** | Нет коэффициента $y_i = q_i / s_i$ (`services/controller/README.md:139`) |
| Поворотные движения | **Отсутствует** | Только 4 подхода в контроллере (`phases.py:18`); в SUMO заданы доли поворотов |
| Соседние светофоры | **Отсутствует** | Изолированный один перекрёсток (`services/simulation/README.md:129`) |
| Затор ниже по потоку | **Отсутствует** | Наблюдаются только входящие рёбра `{a}_in` (`runner.py:176-184`) |
| Изменение спроса | **Частично** | Пересчёт каждый цикл (`runner.py:199`), но без сглаживания и без тестов на пики |
| Пешеходы и ОТ | **Отсутствует** | Нет пешеходных фаз и приоритета ОТ (`services/simulation/README.md:129`) |
| Ограничения безопасности | **Полностью** | `validate_config` и `check_plan_safety` (`phases.py:114-213`) |
