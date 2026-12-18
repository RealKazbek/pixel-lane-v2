"""Generate the Wokwi wiring and a map preview from the original R03 coordinates."""
import csv
import html
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
layout = json.loads((ROOT / "layout.json").read_text())
with (ROOT / "head_pinout.csv").open(encoding="utf-8-sig") as stream:
    pinout = list(csv.DictReader(stream, delimiter=";"))

SCALE = 4
SIZES = dict.fromkeys("ABC", 168)
DATA_COLORS = {"A": "#17a085", "B": "#9753c9", "C": "#2574d8"}
ZONE_LABEL_OFFSETS = {
    "ROS-03": (-34, -3), "RON-02": (4, -3), "EGS-01": (-35, -4),
    "EGN-01": (6, 3), "RON-01": (-29, 10), "GAS-03": (-46, -6),
    "MYE-01": (-40, 4), "MYW-01": (3, -8), "GAN-01": (6, 5),
}
LAMP_COLORS = {"R": "#e33e42", "Y": "#db9b00", "G": "#28935d"}
diagram = dict(version=1, author="Pixel Lane R03", editor="wokwi", parts=[], connections=[])
parts = diagram["parts"]
connections = diagram["connections"]


def part(kind, name, x, y, **attrs):
    parts.append(dict(type=kind, id=name, left=round(x, 2), top=round(y, 2), attrs=attrs))


def label(name, x, y, text):
    part("wokwi-text", name, x, y, text=text)


def wire(source, target, color="", route=()):
    connections.append([source, target, color, list(route)])


def resistor(name, x, y, ohms, source, target, color):
    part("wokwi-resistor", name, x, y, value=str(ohms))
    wire(source, name + ":1", color)
    wire(name + ":2", target, color)


def power(name, pin="VCC"):
    wire("esp:5V", name + ":" + pin)
    wire("esp:GND.1", name + ":GND")


label("title", 0, -100, "PIXEL LANE R03  /  Абая – Сатпаева  /  600 × 600 мм")
label("legend", 0, -67, "Север ↑     A – бирюзовый    B – фиолетовый    C – синий")
label("electronics", 2490, -65, "ESP32 · U1/U2 74HCT14 · U3–U8 74HC595")
label("rails", 2490, -31, "+5 V и общая GND подключены. Силовые провода скрыты для читаемости.")
part("board-esp32-devkit-c-v4", "esp", 2520, 85)
part("chip-74hct14", "U1", 2770, 35)
part("chip-74hct14", "U2", 2770, 335)
power("U1")
power("U2")
for register in range(3, 9):
    part("wokwi-74hc595", f"U{register}", 3130, 80 + 355 * (register - 3))
    power(f"U{register}")
    wire("esp:5V", f"U{register}:MR")
    wire("U2:2Y", f"U{register}:SHCP", "#2965ad")
    wire("U2:3Y", f"U{register}:STCP", "#8f4cb0")
    wire("U2:4Y", f"U{register}:OE", "#c45328")
    if register == 3:
        wire("U2:1Y", "U3:DS", "#197481")
    else:
        wire(f"U{register - 1}:Q7S", f"U{register}:DS", "#197481")

for gate, (gpio, pull, color) in enumerate([
    (23, "GND.1", "#197481"), (18, "3V3", "#2965ad"),
    (19, "3V3", "#8f4cb0"), (21, "GND.1", "#c45328"),
], 1):
    wire(f"esp:{gpio}", f"U2:{gate}A", color)
    resistor(f"PU{gpio}", 2580, 435 + 37 * gate, 10000, f"esp:{gpio}", f"esp:{pull}", "")
for gate in (5, 6):
    wire("esp:GND.1", f"U2:{gate}A")

for i, branch in enumerate("ABC"):
    first, second = 2 * i + 1, 2 * i + 2
    gpio = 25 + i
    color = DATA_COLORS[branch]
    wire(f"esp:{gpio}", f"U1:{first}A", color)
    wire(f"U1:{first}Y", f"U1:{second}A", color)
    resistor(f"PU{gpio}", 2580, 185 + 32 * i, 10000, f"esp:{gpio}", "esp:GND.1", "")
    part("wokwi-resistor", f"DATA_{branch}", 2970, 48 + 38 * i, value="330")
    wire(f"U1:{second}Y", f"DATA_{branch}:1", color)

for junction in layout["junctions"]:
    x, y = (v * SCALE for v in junction["xy_mm"])
    label("label_" + junction["id"], x + 50, y - 38,
          junction["id"] + "  " + " × ".join(junction["roads"]))

for head in layout["heads"]:
    name = head["id"]
    x, y = (v * SCALE for v in head["xy_mm"])
    part("chip-traffic-light", name, x - 12, y - 30)
    label("label_" + name, x + 41, y + 15, name)
    wire("esp:5V", f"{name}:COM")

output_bits = set()
for row in pinout:
    name, color, register = (row[k] for k in ("Головка на карте", "Цвет", "Регистр"))
    bit = int(row["Индекс бита"])
    output_bits.add(bit)
    expected = 24 * ((int(name[1:3]) * 2 - (2 if name[-1] == "A" else 1)) // 7)
    expected += 3 * ((int(name[1:3]) * 2 - (2 if name[-1] == "A" else 1)) % 7)
    assert bit == expected + "RYG".index(color)
    assert register == f"U{3 + bit // 8}"
    assert row["Выход"] == "Q" + "ABCDEFGH"[bit % 8]
    resistor(f"R_{name}_{color}", 3380, 27 + bit * 48, int(row["Резистор Ом"]),
             f"{register}:Q{bit % 8}", f"{name}:{color}", LAMP_COLORS[color])
assert len(output_bits) == len(pinout) == 42

counts = Counter()
for branch, size in SIZES.items():
    previous = f"DATA_{branch}:2"
    pieces = sorted((piece for piece in layout["pieces"] if piece["chain"] == branch),
                    key=lambda piece: piece["order"])
    for piece in pieces:
        zone = piece["id"]
        (x1, y1), (x2, y2) = piece["xy_mm"]
        n = piece["rgb_addresses"]
        assert counts[branch] == piece["rgb_address_start"]
        label_dx, label_dy = ZONE_LABEL_OFFSETS.get(zone, (3, -8))
        label(f"zone_{zone}", ((x1 + x2) / 2 + label_dx) * SCALE,
              ((y1 + y2) / 2 + label_dy) * SCALE,
              f"{zone} · {branch} {counts[branch]}–{counts[branch] + n - 1}")
        for i in range(n):
            fraction = (i + 0.5) / n
            x = (x1 + fraction * (x2 - x1)) * SCALE
            y = (y1 + fraction * (y2 - y1)) * SCALE
            pixel = f"{zone}_{i:02}"
            part("wokwi-neopixel", pixel, x - 12, y - 12)
            wire("esp:5V", f"{pixel}:VDD")
            wire("esp:GND.1", f"{pixel}:VSS")
            wire(previous, f"{pixel}:DIN", DATA_COLORS[branch] if i == 0 else "")
            previous = f"{pixel}:DOUT"
            counts[branch] += 1
    assert counts[branch] == size

assert len({part["id"] for part in parts}) == len(parts)
(ROOT / "diagram.json").write_text(json.dumps(diagram, ensure_ascii=False, indent=2) + "\n")
print(f"{len(parts)} components, {len(connections)} connections; RGB {dict(counts)}")

svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="-20 -65 850 710">',
       '<rect x="-20" y="-65" width="850" height="710" fill="#111c2a"/>',
       '<rect x="0" y="0" width="600" height="600" fill="#182737" stroke="#688095"/>',
       '<g font-family="DejaVu Sans, sans-serif" fill="#e5f1f7">',
       '<text x="0" y="-35" font-size="22" font-weight="bold">PIXEL LANE R03 · АБАЯ</text>',
       '<text x="0" y="-15" font-size="12">600 × 600 мм · координаты R03 · север ↑</text>']
for road in layout["roads"]:
    points = " ".join(f"{x:.2f},{y:.2f}" for x, y in road["xy_mm"])
    svg.append(f'<polyline points="{points}" fill="none" stroke="#425365" stroke-width="1.2"/>')
for piece in layout["pieces"]:
    (x1, y1), (x2, y2) = piece["xy_mm"]
    color = DATA_COLORS[piece["chain"]]
    caption = piece["id"]
    svg.append(f'<path d="M{x1},{y1} L{x2},{y2}" stroke="{color}" stroke-width="3"/>')
    dx, dy = ZONE_LABEL_OFFSETS.get(caption, (3, -4))
    svg.append(f'<text x="{(x1+x2)/2+dx}" y="{(y1+y2)/2+dy}" font-size="7">{caption}</text>')
for head in layout["heads"]:
    x, y = head["xy_mm"]
    svg.append(f'<circle cx="{x}" cy="{y}" r="3" fill="#ffcf64"/>')
    svg.append(f'<text x="{x+5}" y="{y-2}" font-size="7">{head["id"]}</text>')
svg.append('<text x="619" y="22" font-size="12" font-weight="bold">Перекрёстки</text>')
for i, junction in enumerate(layout["junctions"]):
    y = 49 + 43 * i
    a, b = map(html.escape, junction["roads"])
    svg.extend([f'<text x="619" y="{y}" font-size="10">{junction["id"]} · {a}</text>',
                f'<text x="651" y="{y+14}" font-size="10">× {b}</text>'])
for i, (branch, color) in enumerate(DATA_COLORS.items()):
    y = 370 + 23 * i
    svg.append(f'<path d="M620,{y} h24" stroke="{color}" stroke-width="4"/>')
    svg.append(f'<text x="653" y="{y+4}" font-size="11">{branch} · 168 RGB</text>')
svg.append('<text x="0" y="625" font-size="10">Дороги © OpenStreetMap contributors · ODbL</text>')
svg.append("</g></svg>")
(ROOT / "r03-layout.svg").write_text("\n".join(svg) + "\n")
