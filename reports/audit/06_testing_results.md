# 06. Результаты тестирования и верификации

Все проверки выполнялись в режиме только чтения без установки зависимостей и изменения файлов проекта.

| Компонент / Проверка | Команда | Статус | Наблюдаемый результат |
|---|---|---|---|
| `services/controller` (pytest) | `python3 -m pytest -q` | **BLOCKED** | `/opt/homebrew/opt/python@3.15/bin/python3.15: No module named pytest` |
| `services/simulation` (pytest) | `python3 -m pytest -q` | **BLOCKED** | `No module named pytest` |
| `services/vision` (pytest) | `python3 -m pytest -q` | **BLOCKED** | `No module named pytest` |
| `services/api` (pytest) | `python3 -m pytest -q` | **BLOCKED** | `No module named pytest` |
| `apps/web` (lint) | `npm run lint` | **BLOCKED** | `sh: eslint: command not found` (`node_modules` отсутствует) |
| `apps/web` (build) | `npm run build` | **BLOCKED** | `sh: next: command not found` (`node_modules` отсутствует) |
| `apps/web` (TypeScript) | `npx tsc --noEmit` | **FAILED / BLOCKED** | Ошибки `TS2307` / `TS2882` из-за отсутствия `next`, `react`, `lucide-react` в `node_modules` |
| SUMO / TraCI | `sumo --version` | **BLOCKED** | `sumo not found`; `/Users/kazbek/Desktop/sumo/install-macos-arm64/bin/sumo` не существует |

## Вывод
В текущей среде отсутствуют установленные виртуальные окружения Python (`.venv`), `node_modules` во фронтенде и бинарный файл `sumo`. Поэтому ни один автоматический тест или сборка не могли быть выполнены.
