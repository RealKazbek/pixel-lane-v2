# Руководство по презентации для преподавателя (3–5 минут)

## 1. Проверенные команды запуска
- **Интерактивное меню:**
  ```bash
  .venv/bin/python scripts/demo.py
  ```
- **Сравнение Fixed vs PL-ATC V3 (по сценариям `normal`, `high`, `asymmetric`, `surge`, `time_varying`):**
  ```bash
  .venv/bin/python scripts/demo.py --mode compare --scenario surge
  ```
- **Демонстрация района Алматы (25 светофоров):**
  ```bash
  .venv/bin/python scripts/demo.py --mode district
  ```

## 2. Сценарий показа (3–5 минут)
1. **Введение (30 с):** Показать перекрёсток `almaty_single` (реальная геометрия из OpenStreetMap, Алматы) и живой вывод приоритетов в терминале.
2. **Режим 1 — Fixed (1 мин):** Запустить `1. Fixed Traffic Lights`.
3. **Режим 2 — PL-ATC V3 (1.5 мин):** Запустить `2. PL-ATC V3 Adaptive Traffic Lights`, показать динамическое перераспределение фаз `[t=89s] TLS 260711055: ...`.
4. **Итоги сравнения (1 мин):** Показать [final_comparison_table_ru.md](file:///Users/kazbek/Projects/pixel-lane-v2/reports/demo/final_comparison_table_ru.md) и график [final_comparison_ru.png](file:///Users/kazbek/Projects/pixel-lane-v2/reports/demo/final_comparison_ru.png).
5. **Масштабирование (30 с):** При наличии времени показать `5. Almaty District — 25 Traffic Lights`.
