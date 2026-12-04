# Руководство по презентации для преподавателя (Almaty City & HARD MODE)

## Проверенные команды запуска
- **Интерактивное меню (0–9):**
  ```bash
  .venv/bin/python scripts/demo.py
  ```
- **Город Алматы (142 светофора, HARD MODE):**
  ```bash
  .venv/bin/python scripts/demo.py --mode city --difficulty hard
  ```
- **Сравнение Fixed vs PL-ATC V3 на всём городе:**
  ```bash
  .venv/bin/python scripts/demo.py --mode compare --network almaty_city --difficulty hard
  ```
