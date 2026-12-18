# Pixel Lane R03 в Wokwi

Локальный проект для **Wokwi for VS Code**. В комплекте исходные координаты R03, прошивка, FastAPI, сеть SUMO, схема и две модели Custom Chips с исходниками и готовыми WASM-файлами.

Схема содержит одну ESP32, 7 перекрёстков с 14 независимо управляемыми головками и 18 направленных дорожных зон. Три цепочки A/B/C содержат по 168 адресов, всего 504. Из них 40 маскируются прошивкой на утверждённых участках. Каждый отрезок представлен цепочкой штатных Wokwi NeoPixel, чтобы разместить адреса вдоль его исходной наклонной оси. Вид сверху со всеми осями OSM находится в `r03-layout.svg`.

## Запуск на MacBook

1. Распакуйте ZIP и откройте папку `Pixel_Lane_R03_Wokwi` в VS Code. Установите расширения [Wokwi for VS Code](https://marketplace.visualstudio.com/items?itemName=Wokwi.wokwi-vscode) и [PlatformIO IDE](https://marketplace.visualstudio.com/items?itemName=platformio.platformio-ide). Активируйте лицензию Wokwi, если расширение запросит её.
2. В терминале из корня проекта выполните команды ниже. Используйте Python 3.11 или 3.12.

   ```sh
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r integration/requirements.txt
   cd integration
   PL_MODE=FIXED python -m uvicorn app:app --host 127.0.0.1 --port 8080
   ```

   Если у `eclipse-sumo==1.29.0` нет пакета для вашей версии macOS или Python, установите [SUMO 1.29.0](https://sumo.dlr.de/docs/Downloads.php) отдельно, затем выполните `python -m pip install 'traci==1.29.0' 'sumolib==1.29.0' 'fastapi==0.141.1' 'uvicorn==0.52.1' 'pyproj>=3.6,<4'` в том же окружении. При запуске задайте `PL_SUMO=/полный/путь/к/sumo`, если бинарник отсутствует в PATH.
3. Откройте [локальную карту](http://127.0.0.1:8080/demo). Для проверки JSON используйте `curl http://127.0.0.1:8080/api/hardware/v1/r03/frame`. После старта SUMO ответ должен содержать `synthetic:false` и возрастающий `seq`.
4. Для первого запуска используйте включённую в ZIP прошивку. После изменений исходников выполните `pio run -e wokwi` в терминале PlatformIO из корня проекта. В VS Code вызовите **Wokwi: Start Simulator** (⌘⇧P). Виртуальный ESP32 использует `Wokwi-GUEST` и обращается к FastAPI через встроенный Private IoT Gateway по адресу `host.wokwi.internal:8080`. В Serial Monitor после первого принятого кадра появится `R03 frame … applied`.
5. Сверьте цвета с локальной картой. G/Y/R на дорогах соответствуют свободному, замедленному и плотному движению в SUMO. Затем остановите FastAPI через Ctrl+C. Примерно через 1,5 секунды после последнего принятого кадра должны погаснуть дороги и светофоры, а в Serial Monitor должен появиться `R03 timeout: lights off`. После повторного запуска FastAPI ESP32 должен принять кадр новой сессии.
6. Для смены сценария перезапустите FastAPI с `PL_MODE=ADAPTIVE` или `PL_MODE=RUSH_HOUR`. Режим `TEST` предназначен для проверки сервера. По исходным правилам прошивка принимает только кадры реальной симуляции SUMO, поэтому кадры `TEST` пропускаются.

HTTP и TraCI используют исходный стенд R03. Режим ADAPTIVE сохраняет его локальную эвристику. Он не требует запуска основного Next.js и PL-ATC.

## Схема и совместимость

| Узел | Реализация в симуляции |
| --- | --- |
| ESP32 | ESP32-DevKitC V4, исходные семь GPIO |
| U1 / дороги | цифровой 74HCT14, два инвертора и 330 Ω на каждую линию GPIO25/26/27 |
| U2 / светофоры | цифровой 74HCT14, инверсия SER, CLK, LAT и OE на GPIO23/18/19/21 |
| U3–U8 | шесть штатных Wokwi 74HC595, исходные биты, подтяжки и резисторы 1,2 кΩ |
| J01A–J07B | повторно используемый Custom Chip Traffic Light, COM на +5 В и независимые активные низкие входы R/Y/G |
| 18 отрезков | последовательно адресуемые WS2812-совместимые NeoPixel, окрашены перемычки DATA между отрезками |
| Питание | общая виртуальная шина +5 В и GND. Ток БП, предохранители, развязка и падение напряжения относятся к физической схеме R03 |

В физической головке для сохранения схемы нужен общий анод и отдельный катод на каждый цвет. У готовых головок могут быть встроенные резисторы, другой общий вывод или встроенный контроллер. Совместимость с конкретной моделью проверяется по распиновке и спецификации до подключения. Дополнительные резисторы для готового изделия выбираются после проверки встроенных.

## Файлы и повтор проверок

- `diagram.json`, `wokwi.toml`, `platformio.ini`, `src/main.cpp`, `src/layout.h`
- `chips/` — исходники, описания выводов и собранные WASM
- `layout.json`, `head_pinout.csv`, `generate_diagram.py` — входные данные R03 и генератор
- `integration/` — FastAPI, сеть SUMO, TraCI, привязка направлений и веб-карта
- `r03-layout.svg` и `r03-layout.png` — обзор размещения
- `visuals/` — отдельные листы электрической схемы
- `TEST_RESULTS.md` — результаты и границы проверки

```sh
python3 tests/verify_diagram.py
node tests/verify_chips.cjs
cd integration
python smoke.py  # активируйте .venv перед запуском
```

Чтобы пересобрать Custom Chips с Clang/LLD, выполните для `traffic-light` и `74hct14`:

```sh
for chip in traffic-light 74hct14; do
  clang --target=wasm32-unknown-unknown -Os -nostdlib \
    -Wl,-z,stack-size=8192 -Wl,--import-memory -Wl,--export-table -Wl,--no-entry \
    -o "chips/$chip.chip.wasm" "chips/$chip.chip.c"
done
```

Геометрия дорог © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL.
