# Отчёт по HARD MODE и уровням сложности

Реализованы 4 уровня синтетического спроса:
- `easy`: `1 000` ТС
- `normal`: `3 000` ТС
- `hard`: `6 000` ТС
- `extreme`: `8 000` ТС (с пиковым выбросом в середине симуляции)

## Результаты `almaty_city` (`HARD`, 6 000 ТС, 300 с, `seed=42`)
- **Fixed:** `mean_waiting_time_s = 54.208` с, `completed = 338`, `unfinished = 5515`, время расчёта `5.97` с.
- **PL-ATC V3:** `mean_waiting_time_s = 58.211` с, `completed = 309`, `unfinished = 5543` (`+7.4%`), время расчёта `10.52` с.
График: [city_comparison_chart.png](file:///Users/kazbek/Projects/pixel-lane-v2/reports/demo/city_comparison_chart.png).
