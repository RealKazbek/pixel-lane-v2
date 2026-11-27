"""Pixel Lane V2 — толық демо конвейер (ТЗ, 1-бөлім):

    видео → танылған машиналар мен статистика → есептелген фазалар
          → екі (үш) симуляция → күту, кезек және өткізу графиктері

Әр қадам модульдің өз CLI-ы арқылы іске қосылады — модульдер бір-біріне
тәуелсіз қалады, ал конвейер олардың JSON келісімшарттары арқылы байланысады.

Іске қосу (репозиторий түбірінен):
    python scripts/run_pipeline.py                   # толық конвейер
    python scripts/run_pipeline.py --download-video  # тест видеосын бірге жүктеу
    python scripts/run_pipeline.py --reuse-tracks    # tracks.csv бар болса, YOLO-ны қайта қоспау
    python scripts/run_pipeline.py --sumo-gui        # соңында sumo-gui демо терезесі
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VISION = ROOT / "services" / "vision"
CONTROLLER = ROOT / "services" / "controller"
SIMULATION = ROOT / "services" / "simulation"

VIDEO_URL = "https://upload.wikimedia.org/wikipedia/commons/1/18/Intersection_Pie-IX-Sherbrooke.webm"
DEFAULT_VIDEO = ROOT / "data" / "intersection_pie_ix_sherbrooke.webm"
OUT = ROOT / "outputs"
DEMO = OUT / "demo"


class StepFailed(RuntimeError):
    pass


def step(title: str, args: list[str], log: list[dict]) -> str:
    """Модуль CLI-ын іске қосады; қате болса конвейер түсінікті хабармен тоқтайды."""
    print(f"\n=== {title} ===\n$ python {' '.join(args)}", flush=True)
    started = time.perf_counter()
    proc = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True)
    elapsed = round(time.perf_counter() - started, 1)
    output = proc.stdout.strip()
    tail = "\n".join(output.splitlines()[-12:])
    if tail:
        print(tail)
    log.append({"step": title, "command": "python " + " ".join(args),
                "seconds": elapsed, "returncode": proc.returncode})
    if proc.returncode != 0:
        err = "\n".join((proc.stderr or "").strip().splitlines()[-8:])
        raise StepFailed(f"'{title}' қадамы сәтсіз аяқталды (код {proc.returncode}).\n{output[-800:]}\n{err}")
    print(f"✓ {elapsed} с", flush=True)
    return output


def download_video(video: Path) -> None:
    """Тест видеосын бөлшектеп жүктейді: прогресс көрсетеді, үзілсе жартылай файл қалмайды."""
    print(f"Видео жүктелуде: {VIDEO_URL}", flush=True)
    video.parent.mkdir(parents=True, exist_ok=True)
    partial = video.with_suffix(video.suffix + ".part")
    req = urllib.request.Request(VIDEO_URL, headers={
        "User-Agent": "pixel-lane-v2-demo/1.0 (graduation project; python-urllib)"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp, open(partial, "wb") as f:
            total = int(resp.headers.get("Content-Length") or 0)
            done, last_report = 0, 0.0
            while chunk := resp.read(1 << 20):
                f.write(chunk)
                done += len(chunk)
                if time.perf_counter() - last_report > 5:
                    pct = f" ({done * 100 // total} %)" if total else ""
                    print(f"  {done / 1e6:.1f} МБ{pct}", flush=True)
                    last_report = time.perf_counter()
        partial.replace(video)
    except (OSError, ValueError) as err:
        partial.unlink(missing_ok=True)
        raise StepFailed(f"Видеоны жүктеу мүмкін болмады: {err}\n"
                         f"Қолмен жүктеп, {video} жолына сақтаңыз:\n  curl -L -o {video} \"{VIDEO_URL}\"")
    print(f"✓ {video.stat().st_size / 1e6:.1f} МБ", flush=True)


def read_json(path: Path):
    return json.loads(path.read_text())


def write_summary(args, video: Path, log: list[dict]) -> Path:
    tracks = read_json(OUT / "tracks_summary.json")
    counts = read_json(OUT / "counts.json")
    evaluation = read_json(OUT / "evaluation.json") if (OUT / "evaluation.json").exists() else None
    plan_fixed = read_json(DEMO / "plan_fixed.json")
    plan_adaptive = read_json(DEMO / "plan_from_video.json")
    plan_example = read_json(DEMO / "plan_adaptive_example.json")
    sim = read_json(DEMO / "simulation" / "summary.json")

    def greens(plan):
        return " / ".join(f"{p['id']} {p['green_seconds']} с" for p in plan["phases"])

    last = counts[-1]
    lines = [
        "# Pixel Lane V2 — демо нәтижесі",
        "",
        f"Видео: `{video.relative_to(ROOT) if video.is_relative_to(ROOT) else video}`",
        "",
        "## 1. Vision: танылған машиналар мен статистика",
        "",
        f"- Өңделген кадрлар: {tracks['frames_processed']} ({tracks['processing_fps']} FPS), "
        f"бірегей тректер: {tracks['unique_tracks']}",
        f"- Санау ({last['video_offset_s']}–{last['video_offset_s'] + last['interval_seconds']} с): "
        f"{json.dumps(last['vehicle_counts'], ensure_ascii=False)}, барлығы {last['total_vehicles']}",
        f"- Кадрда көрінетін: орташа {last['visible_vehicles']['avg']}, максимум {last['visible_vehicles']['max']}; "
        f"кезек: {json.dumps(last['queue_length'], ensure_ascii=False)}",
        f"- Видеода көрінбеген кіреберістер: {', '.join(last['unobserved_directions']) or '—'}",
    ]
    if evaluation:
        t = evaluation["total"]
        lines.append(f"- Қолмен санаумен салыстыру: қолмен {t['manual']}, бағдарлама {t['program']}, "
                     f"precision {t['precision']}, recall {t['recall']}")
    lines += [
        "- Файлдар: `outputs/tracks.mp4`, `outputs/counts.json`, `outputs/counts_review.mp4`, "
        "`outputs/count_review_sheet.jpg`",
        "",
        "## 2. Controller: есептелген фазалар",
        "",
        f"- Тұрақты жоспар: {greens(plan_fixed)}",
        f"- Видео деректерінен: режим `{plan_adaptive['mode']}` — {greens(plan_adaptive)}",
    ]
    if plan_adaptive.get("fallback_reason"):
        lines.append(f"  - Себебі: {plan_adaptive['fallback_reason']}")
    lines += [
        f"- ТЗ мысалы деректерінен (4 кіреберіс): режим `{plan_example['mode']}` — {greens(plan_example)}",
        "",
        "## 3. Simulation: SUMO эксперименті",
        "",
        f"Seed: {sim['seeds']}, әр прогон {sim['simulation_seconds']} с, қате прогондар: {len(sim['failed'])}.",
        "",
        "| Сценарий | Режим | Күту, с | Кезек, көлік | Өткізу, көлік | Жол уақыты, с |",
        "|---|---|---|---|---|---|",
    ]
    for r in sim["summary"]:
        lines.append(f"| {r['scenario_id']} | {r['mode']} | {r['average_waiting_time_s']} ± "
                     f"{r['average_waiting_time_s_std']} | {r['average_queue_length_vehicles']} | "
                     f"{r['throughput_vehicles']} | {r['average_travel_time_s']} |")
    lines += [
        "",
        "Графиктер:",
        "",
    ]
    for name in ("average_waiting_time_s", "average_queue_length_vehicles", "throughput_vehicles"):
        lines.append(f"![{name}](simulation/{name}.png)")
    lines += [
        "",
        "## Қадамдар",
        "",
        "| Қадам | Уақыт, с |",
        "|---|---|",
        *[f"| {s['step']} | {s['seconds']} |" for s in log],
        "",
        "Барлық сандар осы іске қосудан алынды (`outputs/`).",
    ]
    path = DEMO / "summary.md"
    path.write_text("\n".join(lines) + "\n")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pixel Lane V2 толық демо конвейер.")
    parser.add_argument("--video", default=str(DEFAULT_VIDEO))
    parser.add_argument("--download-video", action="store_true",
                        help="Видео жоқ болса, Wikimedia Commons-тан жүктеу (CC BY-SA 4.0, ~82 МБ)")
    parser.add_argument("--reuse-tracks", action="store_true",
                        help="outputs/tracks.csv бар болса, YOLO + ByteTrack қадамын өткізу")
    parser.add_argument("--device", default=None, help="YOLO құрылғысы: cpu, mps, cuda:0")
    parser.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument("--sumo-gui", action="store_true", help="Соңында sumo-gui демо (S3, adaptive)")
    args = parser.parse_args(argv)

    video = Path(args.video).resolve()
    DEMO.mkdir(parents=True, exist_ok=True)
    log: list[dict] = []

    try:
        if not video.is_file():
            if not args.download_video:
                raise StepFailed(f"Видео табылмады: {video}\n"
                                 "Жүктеу үшін: python scripts/run_pipeline.py --download-video")
            download_video(video)

        rel_video = str(video.relative_to(ROOT)) if video.is_relative_to(ROOT) else str(video)
        device = ["--device", args.device] if args.device else []

        # --- Vision
        step("Vision: видеоны тексеру", ["services/vision/check_video.py", rel_video], log)
        if args.reuse_tracks and (OUT / "tracks.csv").exists() and (OUT / "tracks_summary.json").exists():
            print("\n=== Vision: YOLO + ByteTrack ===\noutputs/tracks.csv қайта қолданылады (--reuse-tracks)")
        else:
            step("Vision: YOLO + ByteTrack", ["services/vision/tracker.py", rel_video,
                                              "--config", "services/vision/config.example.json", *device], log)
        step("Vision: санау сызықтары", ["services/vision/counter.py"], log)
        step("Vision: тексеру видеосы мен парағы", ["services/vision/review.py", rel_video], log)
        truth = VISION / "evaluation" / "manual_count_pie_ix_17_47.csv"
        if video == DEFAULT_VIDEO.resolve() and truth.exists():
            step("Vision: қолмен санаумен салыстыру",
                 ["services/vision/evaluate.py", "--truth", str(truth.relative_to(ROOT))], log)

        # --- Controller
        step("Controller: тұрақты жоспар",
             ["services/controller/fixed.py", "--output", "outputs/demo/plan_fixed.json"], log)
        step("Controller: видео деректерінен жоспар",
             ["services/controller/adaptive.py", "--traffic", "outputs/counts.json",
              "--output", "outputs/demo/plan_from_video.json"], log)
        step("Controller: ТЗ мысалынан адаптивті жоспар",
             ["services/controller/adaptive.py", "--traffic", "services/controller/examples/traffic_input.json",
              "--output", "outputs/demo/plan_adaptive_example.json"], log)

        # --- Simulation
        step("Simulation: S1–S3 × fixed / fixed_tuned / adaptive",
             ["services/simulation/experiments.py", "--seeds", *map(str, args.seeds),
              "--out", "outputs/demo/simulation"], log)

        summary = write_summary(args, video, log)
    except StepFailed as err:
        print(f"\n✗ {err}")
        return 1

    print(f"\n=== Дайын ===\nҚорытынды: {summary.relative_to(ROOT)}")
    if args.sumo_gui:
        subprocess.run([sys.executable, "services/simulation/runner.py", "--scenario", "S3_high",
                        "--mode", "adaptive", "--seed", "1", "--gui"], cwd=ROOT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
