# 03. Пайплайн импорта OpenStreetMap (`osm_import.py`)

- Источник: Overpass API, bbox `43.2323,76.9345,43.2477,76.9555` (район пр. Абая / пр. Назарбаева, Алматы).
- Локальный кэш: `services/simulation/data/osm/almaty_district.osm` (`1 467 795` байт).
- Конвертация: `netconvert` с `--tls.guess-signals=true`, `--junctions.join=true`, `--no-turnarounds=true`.
