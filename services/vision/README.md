# Vision service

Көлікті тану (A1), трекинг (A2) және санау (A3) модулі.

| Кезең | Файл | Күйі |
|---|---|---|
| A1. Детекция (YOLO) | `detector.py` | ✅ дайын |
| A2. Трекинг (ByteTrack) | `tracker.py` | ✅ дайын |
| A3. Санау сызығы | `counter.py` | ⏳ келесі кезең |

## Орнату

Python 3.12 керек. Репозиторий түбірінен:

```sh
python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r services/vision/requirements.txt
```

YOLO салмақтары (`models/yolo11n.pt`, ~5,4 МБ) бірінші іске қосқанда автоматты түрде жүктеледі. `*.pt` файлдары git-ке кірмейді. Командалар репозиторий түбірінен іске қосылады.

## Тест видео

Демо үшін Wikimedia Commons-тағы ашық лицензиялы видео қолданылады:

- **Файл:** [Intersection Pie-IX-Sherbrooke.webm](https://commons.wikimedia.org/wiki/File:Intersection_Pie-IX-Sherbrooke.webm) — Монреаль, бағдаршамды қиылыс, 60,6 с, 1920×1080
- **Лицензия:** [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) — авторы мен лицензиясы файл бетінде көрсетілген

Видео репозиторийге кірмейді (`data/` — `.gitignore` ішінде). Жүктеу:

```sh
mkdir -p data
curl -L -o data/intersection_pie_ix_sherbrooke.webm \
  "https://upload.wikimedia.org/wikipedia/commons/1/18/Intersection_Pie-IX-Sherbrooke.webm"
```

## Іске қосу

1. Видео оқылатынын тексеру (FPS, өлшем, кадр саны):

```sh
python services/vision/check_video.py data/intersection_pie_ix_sherbrooke.webm
```

2. Детекция — рамкалы видео мен қорытынды JSON:

```sh
python services/vision/detector.py data/intersection_pie_ix_sherbrooke.webm \
  --output outputs/detections.mp4 --summary outputs/detections_summary.json
```

Параметрлер: `--config` (JSON), `--model`, `--conf` (сенімділік шегі, әдепкі 0.35), `--device` (`cpu` / `mps` / `cuda:0`), `--max-frames`, `--fps`, `--show` (терезеде көрсету, `q` — шығу).

3. Трекинг (A2) — ID мен траекториясы бар видео, әр кадрдағы тректер CSV, қорытынды JSON:

```sh
python services/vision/tracker.py data/intersection_pie_ix_sherbrooke.webm --device mps
```

Шығыс: `outputs/tracks.mp4`, `outputs/tracks.csv`, `outputs/tracks_summary.json`. Параметрлер detector-мен бірдей, қосымша `--tracker` (әдепкі `bytetrack.yaml`) және `--csv`.

## Трекинг қалай жұмыс істейді

- YOLO әр кадрда рамкаларды табады (шегі 0.1 — ByteTrack әлсіз рамкаларды екінші кезеңде пайдаланады), ByteTrack оларды алдыңғы кадрлардағы тректермен байланыстырып `track_id` береді.
- Трекер әлі растамаған (ID жоқ) рамкалар өткізіліп жіберіледі.
- `TrackHistory` әр ID үшін соңғы 30 центрді (траектория) сақтайды. Машина 30 кадрдан аз уақыт жабылып қалса, сол ID-мен жалғасады; ұзағырақ жоғалса, белсенді тізімнен шығады, бірақ статистикада қалады. Бағдарлама құламайды.
- `tracks.csv` бағандары: `frame, time_s, track_id, class_name, confidence, cx, cy, x1, y1, x2, y2` — A3 санау сызығы осы деректермен жұмыс істейді.

### Тұрақтылық көрсеткіштері (`tracks_summary.json`)

| Өріс | Мағынасы |
|---|---|
| `unique_tracks` | Барлық ID саны. **Өткен машиналар саны емес** |
| `avg_track_frames`, `median_track_frames` | Бір ID қанша кадр өмір сүрді. Жоғары болса — ID тұрақты |
| `short_tracks`, `short_track_ratio` | 5 кадрдан қысқа тректер — жалған немесе үзілген тректердің белгісі |

Тест видеодағы нақты нәтиже: 178 трек, медиана 21 кадр, орташа 57,6 кадр, қысқа тректер 19%. ID нөмірлері реттік емес (#835, #864...) — ultralytics ByteTrack ID-ді растаудан өтпеген тректерге де береді.

### Камера қозғалысы

Тест видеодағы камера тұрақты емес. Кадрлар арасындағы ығысу (phase correlation) бойынша камера шамамен **2–16 с** және **48–50 с** аралығында бұрылады, ал **~17–47 с** аралығы салыстырмалы түрде тұрақты. A3 санау сызығы кадр координатасында берілгендіктен, санау осы тұрақты аралықта жүргізілуі керек.

## Кіріс / шығыс

- **Кіріс:** OpenCV оқи алатын видео (mp4, webm, avi...).
- **Кластар:** COCO-дағы `car`, `motorcycle`, `bus`, `truck`. Адам, велосипед, бағдаршам есептелмейді.
- **Әр рамка:** `x1, y1, x2, y2, class_name, confidence`.
- **Қорытынды JSON** (`outputs/detections_summary.json`) мысалы:

```json
{
  "source": "intersection_pie_ix_sherbrooke.webm",
  "frames_processed": 1816,
  "video_fps": 30.0,
  "processing_fps": 25.0,
  "detections_per_class": {"car": 12000, "bus": 400},
  "avg_vehicles_per_frame": 6.83,
  "max_vehicles_in_frame": 14,
  "output_video": "outputs/detections.mp4"
}
```

Сандар — формат мысалы ғана.

## Шектеулер

- `detections_per_class` — «рамка × кадр» қосындысы. Бір машина ондаған кадрда көрінеді, сондықтан бұл **өткен машиналар саны емес**. Нақты санау A2 (трекинг) мен A3 (санау сызығы) арқылы жасалады.
- Камера төмен орналасқанда алыстағы көліктер бір-бірін жабады — детекция толық болмайды.
- Автобус кейде `truck` болып танылады; класс ауысқанда ByteTrack оған жаңа ID беруі мүмкін (тест видеода бір автобус #867 → #795 → #928 болды). Жабылу мен класс ауысуы кезінде мінсіз трекинг кепілдендірілмейді.
- WebM метадеректеріндегі FPS жиі қате болады; `check_video.py` кадрларды нақты санап түзетеді, ал `detector.py` үшін `--fps` арқылы қолмен беруге болады.

## Тесттер

```sh
cd services/vision
python -m pytest -q
```

Тесттер YOLO моделін жүктемейді: класс сүзгісі, сенімділік шегі, рамка салу, қате файлдарды өңдеу, ID жоқ рамкаларды өткізу, траектория ұзындығы, уақытша жоғалған тректің жалғасуы және статистика тексеріледі.
